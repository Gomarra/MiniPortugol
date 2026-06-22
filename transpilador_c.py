# transpilador_c.py
#
# Transpilador Portugol → C
# Percorre a AST já criada pelo AnaliseSintatica/AnaliseSematica.
# NÃO reimporta ANTLR4 — a árvore chega pronta como parâmetro.
 
import logging
import sys
import os
 
# ---------------------------------------------------------------------------
# O Visitor base vem do arquivo gerado pelo ANTLR4 no seu projeto.
# Se não estiver disponível (ex: testes isolados), usa object como fallback.
# ---------------------------------------------------------------------------
try:
    from miniportugolVisitor import miniportugolVisitor as _VisitorBase
except ImportError:
    _VisitorBase = object          # fallback inerte — visit() chamado manualmente
 
# ---------------------------------------------------------------------------
# Mapeamentos
# ---------------------------------------------------------------------------
_OP_COND = {'==': '==', '!=': '!=', '&&': '&&', '||': '||', '>': '>', '<': '<'}
_TIPOS   = {'INT': 'int', 'String': 'char*'}
 
 
# ---------------------------------------------------------------------------
# Visitor principal — percorre a AST e devolve código C como string
# ---------------------------------------------------------------------------
class _VisitorC(_VisitorBase):
 
    def __init__(self):
        self._indent = 0
        self._variaveis: dict[str, str] = {}   # nome → tipo C
 
    # ── utilidades ──────────────────────────────────────────────────────────
    def _tab(self):      return '    ' * self._indent
    def _inc(self):      self._indent += 1
    def _dec(self):      self._indent = max(0, self._indent - 1)
 
    def visit(self, ctx):
        """Despacha para o método visit<NomeRegra> correto."""
        nome = type(ctx).__name__          # ex: "ProgramContext"
        # Remove sufixo "Context" → "Program"
        regra = nome.replace('Context', '')
        metodo = getattr(self, f'visit{regra}', None)
        if metodo:
            return metodo(ctx)
        # Fallback: visita todos os filhos e junta
        try:
            partes = [self.visit(c) for c in ctx.getChildren()
                      if hasattr(c, 'getChildren')]
            return '\n'.join(p for p in partes if p)
        except Exception:
            return ctx.getText() if hasattr(ctx, 'getText') else ''
 
    # ── program ─────────────────────────────────────────────────────────────
    def visitProgram(self, ctx) -> str:
        cabecalho = [
            '#include <stdio.h>',
            '#include <stdlib.h>',
            '#include <string.h>',
            '',
            'int main(void) {',
        ]
        self._inc()
 
        corpo = []
        for decl in ctx.declaracao_variavel():
            corpo.append(self.visitDeclaracao_variavel(decl))
 
        if corpo:                          # linha em branco após declarações
            corpo.append('')
 
        for cmd in ctx.lista_comandos():
            linha = self.visit(cmd)
            if linha:
                corpo.append(linha)
 
        self._dec()
        rodape = [f'', f'{self._tab()}return 0;', '}']
        return '\n'.join(cabecalho + corpo + rodape)
 
    # ── declaração de variáveis ─────────────────────────────────────────────
    def visitDeclaracao_variavel(self, ctx) -> str:
        tipo_portugol = ctx.tipos_variaveis().getText()
        tipo_c = _TIPOS.get(tipo_portugol, 'int')
        nomes  = [tok.getText() for tok in ctx.ID()]
 
        for nome in nomes:
            self._variaveis[nome] = tipo_c
 
        if tipo_c == 'char*':
            declaracoes = ', '.join(f'*{n} = NULL' for n in nomes)
        else:
            declaracoes = ', '.join(nomes)
 
        return f'{self._tab()}{tipo_c} {declaracoes};'
 
    # ── lista_comandos — despacha para o filho concreto ────────────────────
    def visitLista_comandos(self, ctx) -> str:
        filho = ctx.getChild(0)
        return self.visit(filho) if filho else ''
 
    # ── escreva ─────────────────────────────────────────────────────────────
    def visitComando_escreva(self, ctx) -> str:
        expr_ctx  = ctx.expr()
        texto_raw = expr_ctx.getText()
 
        # Literal string → usa direto como formato (ex: printf("oi\n");)
        if texto_raw.startswith('"') and texto_raw.endswith('"'):
            return f'{self._tab()}printf({texto_raw});'
 
        # Variável ou expressão
        expr_c = self._visit_expr(expr_ctx)
        tipo   = self._variaveis.get(texto_raw, 'int')
        fmt    = '"%s"' if tipo == 'char*' else '"%d"'
        return f'{self._tab()}printf({fmt}, {expr_c});'
 
    # ── leia ────────────────────────────────────────────────────────────────
    def visitComando_ler(self, ctx) -> str:
        nome = ctx.ID().getText()
        tipo = self._variaveis.get(nome, 'int')
 
        if tipo == 'char*':
            t = self._tab()
            return (
                f'{t}{{\n'
                f'{t}    char _buf[256];\n'
                f'{t}    scanf("%255s", _buf);\n'
                f'{t}    {nome} = strdup(_buf);\n'
                f'{t}}}'
            )
        return f'{self._tab()}scanf("%d", &{nome});'
 
    # ── se / senao ──────────────────────────────────────────────────────────
    def visitComando_se(self, ctx) -> str:
        cond   = self._visit_condicao(ctx.condicao())
        blocos = ctx.bloco()
        linhas = [f'{self._tab()}if ({cond}) {{']
        self._inc()
        linhas.append(self._visit_bloco_interno(blocos[0]))
        self._dec()
        linhas.append(f'{self._tab()}}}')
 
        if len(blocos) > 1:
            linhas.append(f'{self._tab()}else {{')
            self._inc()
            linhas.append(self._visit_bloco_interno(blocos[1]))
            self._dec()
            linhas.append(f'{self._tab()}}}')
 
        return '\n'.join(linhas)
 
    # ── enquanto ────────────────────────────────────────────────────────────
    def visitComando_enquanto(self, ctx) -> str:
        cond   = self._visit_condicao(ctx.condicao())
        linhas = [f'{self._tab()}while ({cond}) {{']
        self._inc()
        linhas.append(self._visit_bloco_interno(ctx.bloco()))
        self._dec()
        linhas.append(f'{self._tab()}}}')
        return '\n'.join(linhas)
 
    # ── atribuição ──────────────────────────────────────────────────────────
    def visitComando_definir(self, ctx) -> str:
        nome  = ctx.ID().getText()
        valor = self._visit_expr(ctx.expr(0))
        return f'{self._tab()}{nome} = {valor};'
 
    # ── bloco (conteúdo interno, sem as chaves) ─────────────────────────────
    def _visit_bloco_interno(self, ctx) -> str:
        partes = []
        for cmd in ctx.lista_comandos():
            linha = self.visit(cmd)
            if linha:
                partes.append(linha)
        return '\n'.join(partes) if partes else f'{self._tab()}/* vazio */'
 
    # ── condicao ────────────────────────────────────────────────────────────
    def _visit_condicao(self, ctx) -> str:
        esq = self._visit_expr(ctx.expr(0))
        op  = _OP_COND.get(ctx.expr_condicionais().getText(), '==')
        dir = self._visit_expr(ctx.expr(1))
        return f'{esq} {op} {dir}'
 
    # ── expr / termo / fator ────────────────────────────────────────────────
    def _visit_expr(self, ctx) -> str:
        # expr: termo ( (MAIS | MENOS) termo )*
        filhos = list(ctx.getChildren())
        if not filhos:
            return ctx.getText()
 
        resultado = []
        for filho in filhos:
            texto = filho.getText() if hasattr(filho, 'getText') else str(filho)
            if texto in ('+', '-'):
                resultado.append(f' {texto} ')
            elif hasattr(filho, 'fator') or type(filho).__name__.endswith('TermoContext'):
                resultado.append(self._visit_termo(filho))
            elif hasattr(filho, 'getChildren'):
                resultado.append(self._visit_termo(filho))
            else:
                resultado.append(texto)
        return ''.join(resultado)
 
    def _visit_termo(self, ctx) -> str:
        # termo: fator ( (MULT | DIV) fator )*
        filhos = list(ctx.getChildren())
        if not filhos:
            return ctx.getText()
 
        resultado = []
        for filho in filhos:
            texto = filho.getText() if hasattr(filho, 'getText') else str(filho)
            if texto in ('*', '/'):
                resultado.append(f' {texto} ')
            elif hasattr(filho, 'getChildren'):
                resultado.append(self._visit_fator(filho))
            else:
                resultado.append(texto)
        return ''.join(resultado)
 
    def _visit_fator(self, ctx) -> str:
        nome = type(ctx).__name__
 
        if 'NUMEROContext' in nome:
            return ctx.INT().getText()
 
        if 'STRINGContext' in nome:
            return ctx.STRING().getText()
 
        if 'VARIAVELContext' in nome:
            return ctx.ID().getText()
 
        if 'PARENTESESContext' in nome:
            return f'({self._visit_expr(ctx.expr())})'
 
        # Fallback genérico: vê se tem filhos reconhecíveis
        filhos = list(ctx.getChildren()) if hasattr(ctx, 'getChildren') else []
        if not filhos:
            return ctx.getText() if hasattr(ctx, 'getText') else ''
 
        # Nó intermediário inesperado — tenta descer
        if len(filhos) == 1:
            return self._visit_fator(filhos[0])
 
        return ctx.getText()
 
 
# ---------------------------------------------------------------------------
# Classe pública — interface com o Compilador
# ---------------------------------------------------------------------------
class TranspiladorC:
    """
    Fase de transpilação integrada ao Compilador.
    Recebe a AST (já anotada pela análise semântica) e gera código C.
    """
 
    def __init__(self, erro_handler=None):
        self.erro_handler = erro_handler
        self.logger = logging.getLogger(self.__class__.__name__)
 
    def transpilar(self, ast, nome_base_arquivo: str) -> str | None:
        """
        Gera código C a partir da AST.
        Salva em nome_base_arquivo.c e devolve o código como string.
        Retorna None em caso de falha.
        """
        try:
            visitor  = _VisitorC()
            codigo_c = visitor.visitProgram(ast)
        except Exception as exc:
            msg = f"Erro durante a transpilação: {exc}"
            self.logger.error(msg)
            if self.erro_handler:
                self.erro_handler.registrar_erro("Transpilador", 0, 0, msg, "GERAL")
            return None
 
        arquivo_saida = nome_base_arquivo + '.c'
        try:
            with open(arquivo_saida, 'w', encoding='utf-8') as f:
                f.write(codigo_c)
            self.logger.info(f"Código C salvo em: {arquivo_saida}")
        except IOError as exc:
            msg = f"Erro ao salvar {arquivo_saida}: {exc}"
            self.logger.error(msg)
            if self.erro_handler:
                self.erro_handler.registrar_erro("Transpilador", 0, 0, msg, "GERAL")
            return None
 
        return codigo_c
 
 
# ---------------------------------------------------------------------------
# Execução standalone (sem o pipeline completo do compilador)
# ---------------------------------------------------------------------------
def _main_standalone():
    if len(sys.argv) < 2:
        print("Uso: python transpilador_c.py <arquivo.mpo>")
        sys.exit(1)
 
    arquivo_fonte = sys.argv[1]
    if not os.path.isfile(arquivo_fonte):
        print(f"Arquivo não encontrado: {arquivo_fonte}")
        sys.exit(1)
 
    try:
        from antlr4 import CommonTokenStream, FileStream
        from miniportugolLexer import miniportugolLexer
        from miniportugolParser import miniportugolParser
    except ImportError:
        print("Para uso standalone instale: pip install antlr4-python3-runtime==4.13.1")
        sys.exit(1)
 
    entrada = FileStream(arquivo_fonte, encoding='utf-8')
    lexer   = miniportugolLexer(entrada)
    tokens  = CommonTokenStream(lexer)
    parser  = miniportugolParser(tokens)
    ast     = parser.program()
 
    if parser.getNumberOfSyntaxErrors() > 0:
        print("Erros sintáticos. Transpilação abortada.")
        sys.exit(1)
 
    nome_base = arquivo_fonte.rsplit('.', 1)[0]
    codigo_c  = TranspiladorC().transpilar(ast, nome_base)
 
    if codigo_c:
        print(f"\n{'='*60}\nCÓDIGO C GERADO:\n{'='*60}")
        print(codigo_c)
        print(f"{'='*60}\nArquivo salvo: {nome_base}.c")
    else:
        print("Falha na transpilação.")
        sys.exit(1)
 
 
if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    _main_standalone()
 
