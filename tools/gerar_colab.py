"""Gera, em colab/, versões dos notebooks que rodam sozinhos no Google Colab.

Uso (a partir da raiz do repositório):  python tools/gerar_colab.py

Cada notebook gerado leva dentro dele as funções que usa de cap422/, então não
precisa do repositório nem de instalação. Não edite os arquivos de colab/ à mão:
altere o notebook ou o módulo de origem e rode este script de novo. Os arquivos
saem sem saídas: execute-os (no Colab ou no VS Code) antes de entregar.
"""
from __future__ import annotations

import ast
import base64
import re
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
DESTINO = ROOT / "colab"
ALUNO = "Pedro Moraes"

# A ordem importa: plots.py usa funções de tensors2d.py.
MODULOS = ["variational", "dynamics", "tensors2d", "plots"]

NOTEBOOKS = {
    "topic01_tensors/hands_on_01.ipynb": "CAP422_Topico1_Tensor_de_Condutividade.ipynb",
    "topic02_variational/handson_1_euler_lagrange.ipynb": "CAP422_Topico2_HandsOn1_Euler_Lagrange.ipynb",
    "topic02_variational/handson_2_potential_wells.ipynb": "CAP422_Topico2_HandsOn2_Pocos_de_Potencial.ipynb",
    "topic02_variational/handson_3_pendulum.ipynb": "CAP422_Topico2_HandsOn3_Pendulo.ipynb",
}

COMO_RODAR = "No Google Colab, use o menu **Ambiente de execução → Executar tudo**."

# Trechos do texto que só fazem sentido dentro do repositório: (padrão, substituto).
TROCAS_DE_TEXTO = [
    (r"Rode célula por célula[^\n]*", COMO_RODAR),
    (r"A rotina está em `cap422/variational\.py::euler_lagrange\(L, y, x\)` e calcula",
     "A rotina `euler_lagrange(L, y, x)`, definida nas funções auxiliares no começo do notebook, calcula"),
    (r"via `cap422\.dynamics\.integrate`", "pela função `integrate`, definida no começo do notebook"),
]


def nomes_usados(no: ast.AST) -> set[str]:
    return {n.id for n in ast.walk(no) if isinstance(n, ast.Name)}


def nomes_definidos(no: ast.stmt) -> list[str]:
    if isinstance(no, (ast.FunctionDef, ast.ClassDef)):
        return [no.name]
    if isinstance(no, ast.Assign):
        return [n.id for alvo in no.targets for n in ast.walk(alvo) if isinstance(n, ast.Name)]
    return []


def trecho(linhas: list[str], no: ast.stmt) -> str:
    """Código do nó, incluindo decoradores e os comentários logo acima dele."""
    inicio = min([no.lineno] + [d.lineno for d in getattr(no, "decorator_list", [])]) - 1
    while inicio > 0 and linhas[inicio - 1].startswith("#"):
        inicio -= 1
    return "\n".join(linhas[inicio:no.end_lineno])


def celula_de_funcoes(pedidos: set[str]) -> str:
    """Junta as funções pedidas e tudo de que elas dependem dentro de cap422/."""
    definicoes, imports = {}, {}
    for ordem, modulo in enumerate(MODULOS):
        fonte = (ROOT / "cap422" / f"{modulo}.py").read_text(encoding="utf-8")
        linhas = fonte.splitlines()
        for no in ast.parse(fonte).body:
            if isinstance(no, (ast.Import, ast.ImportFrom)):
                if isinstance(no, ast.ImportFrom) and (no.level or no.module == "__future__"):
                    continue
                for apelido in no.names:
                    imports[apelido.asname or apelido.name.split(".")[0]] = trecho(linhas, no)
            else:
                for nome in nomes_definidos(no):
                    definicoes[nome] = ((ordem, no.lineno), no, trecho(linhas, no))

    faltando = pedidos - definicoes.keys()
    if faltando:
        raise SystemExit(f"não encontrei em cap422/: {sorted(faltando)}")

    fila, escolhidos = list(pedidos), {}
    while fila:
        nome = fila.pop()
        posicao, no, codigo = definicoes[nome]
        if posicao in escolhidos:
            continue
        escolhidos[posicao] = (no, codigo)
        fila.extend(nomes_usados(no) & definicoes.keys())

    usados = set().union(*(nomes_usados(no) for no, _ in escolhidos.values()))
    cabecalho = sorted({imports[n] for n in usados & imports.keys()},
                       key=lambda s: (s.startswith("from"), s))
    corpo, anterior = "\n".join(cabecalho), None
    for no, codigo in (escolhidos[p] for p in sorted(escolhidos)):
        juntos = isinstance(no, ast.Assign) and isinstance(anterior, ast.Assign)
        corpo += ("\n" if juntos else "\n\n\n") + codigo
        anterior = no
    return corpo


def separar_preparacao(codigo: str) -> tuple[str, set[str]]:
    """Da célula de preparação, remove o que depende do repositório.

    Devolve a célula nova e os nomes importados de cap422/ com `from ... import`.
    """
    linhas = codigo.splitlines()
    manter, pedidos, usa_out = [], set(), False
    for no in ast.parse(codigo).body:
        texto = "\n".join(linhas[no.lineno - 1:no.end_lineno])
        if isinstance(no, ast.ImportFrom) and no.module.startswith("cap422"):
            if no.module != "cap422":  # `from cap422 import tensors2d as t` é tratado à parte
                pedidos |= {a.name for a in no.names}
            continue
        if re.match(r"(import sys|from pathlib import|ROOT =|sys\.path|import matplotlib$|if )", texto):
            continue
        if re.match(r"OUT(\.| =)", texto):
            usa_out = True
            continue
        manter.append(texto)

    bibliotecas = [t for t in manter if t.startswith(("import ", "from "))]
    comandos = [t for t in manter if t not in bibliotecas]
    if usa_out:
        bibliotecas.insert(0, "from pathlib import Path\n")
        comandos += ['OUT = Path("outputs")  # cópia das figuras em arquivo', "OUT.mkdir(exist_ok=True)"]
    return "\n".join(bibliotecas + [""] + comandos).strip(), pedidos


def converter(origem: Path, destino: Path) -> None:
    nb = nbf.read(origem, as_version=4)
    codigo = [c for c in nb.cells if c.cell_type == "code"]
    preparacao, pedidos = separar_preparacao(codigo[0].source)

    # Chamadas na forma `t.funcao()` (Tópico 1) viram chamadas diretas.
    if "tensors2d as t" in codigo[0].source:
        padrao = re.compile(r"(?<![\w.])t\.(\w+)")
        for celula in codigo[1:]:
            pedidos |= set(padrao.findall(celula.source))
            celula.source = padrao.sub(r"\1", celula.source)
    codigo[0].source = preparacao

    for celula in nb.cells:
        if celula.cell_type == "markdown":
            for padrao_texto, novo in TROCAS_DE_TEXTO:
                celula.source = re.sub(padrao_texto, novo, celula.source)
        else:
            celula.outputs, celula.execution_count = [], None
        celula.metadata = {}

    titulo, _, resto = nb.cells[0].source.partition("\n")
    nb.cells[0].source = f"{titulo}\n\n**Aluno:** {ALUNO}\n\n{resto.lstrip()}"

    posicao = nb.cells.index(codigo[0]) + 1
    nb.cells[posicao:posicao] = [
        nbf.v4.new_markdown_cell(
            "## Funções auxiliares\nFunções usadas nas atividades abaixo. Execute esta célula antes das demais."),
        nbf.v4.new_code_cell(celula_de_funcoes(pedidos)),
    ]

    # Identificadores fixos: gerar de novo sem mudanças produz o mesmo arquivo.
    for i, celula in enumerate(nb.cells):
        celula["id"] = f"celula-{i:02d}"
        if re.search(r"cap422[./]|\bROOT\b", celula.source):
            raise SystemExit(f"{origem.name}, célula {i}: ainda depende do repositório")

    nb.metadata = {
        "colab": {"name": destino.name, "provenance": []},
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"},
    }
    nbf.validate(nb)
    nbf.write(nb, destino)


# ---------- Notebook de notas (só texto), a partir de docs/atividades/ ----------
NOME_NOTAS = "CAP422_Notas_dos_Hands-On_Topicos_1_e_2.ipynb"

CAPA_DAS_NOTAS = f"""# CAP-422: notas sobre os Hands-On dos Tópicos 1 e 2

**Aluno:** {ALUNO}

Explicação dos resultados das quatro atividades. O código e as saídas estão no notebook de cada Hands-On."""

DEDUCAO_ESTACIONARIO = r"""A segunda variação decide o tipo. Com $L = \frac12 m\dot x^2 - V(x)$:

$$\delta^2S=\int_{t_1}^{t_2}\left(m\,\dot\eta^2-V''(x)\,\eta^2\right)dt$$

> **Observação (além do material da aula).** Teste com $\eta = \sin(\pi(t-t_1)/\Delta t)$, onde $\Delta t = t_2 - t_1$:

$$\delta^2S=\frac{\Delta t}{2}\left(\frac{m\pi^2}{\Delta t^2}-V''\right)$$

Com a partícula parada em um **máximo** de V ($V''<0$), $\delta^2S>0$ para esse teste e qualquer outro, e a ação é um mínimo local. Parada em um **mínimo** de V ($V''>0$), a ação deixa de ser mínima quando $\Delta t > \pi\sqrt{m/V''}$."""

# Ajustes de texto: o original é um guia de estudo; as notas são para leitura de outra pessoa.
# Cada padrão precisa ser encontrado, para que uma mudança em docs/ não passe despercebida.
AJUSTES_DAS_NOTAS = {
    "topico01_como_explicar.md": [
        (r"# Tópico 1: como explicar o Hands-On", "# Tópico 1: tensor de condutividade 2D"),
        (r'## Em 30 segundos\n\n"([^\n]*)"', r"## Resumo\n\n\1"),
        (r"## Perguntas que podem fazer", "## Questões complementares"),
    ],
    "topico02_como_explicar.md": [
        (r"# Tópico 2: como explicar os Hands-On", "# Tópico 2: cálculo variacional"),
        (r"> Use este texto[^\n]*\n", ""),
        (r"\*\*Sumário:\*\*[^\n]*\n", ""),
        (r"## O fio que liga os três", "## O que liga as três atividades"),
        (r"o script confere", "o notebook confere"),
        (r"Passo a passo na \[teoria, seção 3\]\([^)]*\)\.",
         "O passo a passo está no notebook do Hands-On 1, item 1.6."),
        (r"Dois contrastes que convencem:", "Dois contrastes:"),
        (r"A conta está na \[teoria, seção 8\]\([^)]*\)\.", lambda _: DEDUCAO_ESTACIONARIO),
        (r"Diga sempre qual está usando\.", "Por isso é preciso indicar qual das duas está em uso."),
        (r"Repare na escala do gráfico: as", "Na escala do gráfico, as"),
        (r"> \*\*Complemento\.\*\*", "> **Observação (além do material da aula).**"),
        (r"\n## Como reproduzir[\s\S]*$", ""),
    ],
}


def imagem_embutida(encontrado: re.Match, pasta: Path) -> str:
    """O Colab não enxerga os arquivos do repositório: a figura vai dentro do texto."""
    dados = base64.b64encode((pasta / encontrado[2]).resolve().read_bytes()).decode()
    return f"![{encontrado[1]}](data:image/png;base64,{dados})"


def texto_das_notas(caminho: Path) -> str:
    texto = caminho.read_text(encoding="utf-8")
    texto = re.sub(r"\n\[Índice\][^\n]*\n", "", texto)
    for padrao, novo in AJUSTES_DAS_NOTAS[caminho.name]:
        texto, trocas = re.subn(padrao, novo, texto)
        if not trocas:
            raise SystemExit(f"{caminho.name}: não encontrei o trecho {padrao!r}")
    texto = re.sub(r"<details>\s*<summary>(?:Pergunta provável: )?(.*?)</summary>\s*(.*?)\s*</details>",
                   lambda m: f"**{m[1][0].upper()}{m[1][1:]}**\n\n{m[2]}", texto, flags=re.S)
    if re.search(r"<details>|\]\([^)]*\.md|\.py\b|teoria", texto):
        raise SystemExit(f"{caminho.name}: sobrou trecho que só faz sentido no repositório")
    return re.sub(r"!\[([^\]]*)\]\(([^)]*\.png)\)",
                  lambda m: imagem_embutida(m, caminho.parent), texto)


def gerar_notas() -> Path:
    textos = [CAPA_DAS_NOTAS]
    for nome in AJUSTES_DAS_NOTAS:
        # Uma célula por seção, para o sumário do Colab funcionar.
        partes = re.split(r"\n(?=##+ )", texto_das_notas(ROOT / "docs" / "atividades" / nome))
        textos += [p.strip().removesuffix("---").strip() for p in partes]
    celulas = [nbf.v4.new_markdown_cell(t) for t in textos]
    for i, celula in enumerate(celulas):
        celula["id"] = f"celula-{i:02d}"
    destino = DESTINO / NOME_NOTAS
    nb = nbf.v4.new_notebook(cells=celulas)
    nb.metadata = {"colab": {"name": destino.name, "provenance": []},
                   "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}}
    nbf.validate(nb)
    nbf.write(nb, destino)
    return destino


if __name__ == "__main__":
    DESTINO.mkdir(exist_ok=True)
    for origem, nome in NOTEBOOKS.items():
        converter(ROOT / origem, DESTINO / nome)
        print("gerado:", DESTINO / nome)
    print("gerado:", gerar_notas())
