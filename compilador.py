# compilador.py  (versão atualizada com transpilação para C)
import logging
from erro import Erro
from analise_lexica import AnaliseLexica
from analise_sintatica import AnaliseSintatica
from analise_semantica import AnaliseSemantica
from transpilador_c import TranspiladorC          # ← NOVA FASE
 
 
class Compilador:
    def __init__(self, nome_arquivo_fonte: str):
        self.nome_arquivo_fonte = nome_arquivo_fonte
        self.logger = logging.getLogger(self.__class__.__name__)
        self.erro_handler = Erro()
 
        # Fases existentes
        self.analise_lexica_mod    = AnaliseLexica(self.erro_handler)
        self.analise_sintatica_mod = AnaliseSintatica(self.erro_handler)
        self.analise_semantica_mod = AnaliseSemantica(self.erro_handler)
 
        # Nova fase: transpilação para C
        self.transpilador_c_mod    = TranspiladorC(self.erro_handler)
 
        self.logger.info(f"Compilador Portugoool inicializado para: {nome_arquivo_fonte}")
 
    # ------------------------------------------------------------------
    def compilar(self) -> bool:
        self.logger.info(f"--- Iniciando compilação de {self.nome_arquivo_fonte} ---")
 
        base = self.nome_arquivo_fonte.rsplit('.', 1)[0]
 
        # ── Fase 1: Análise Léxica ──────────────────────────────────────
        self.logger.info("--- FASE: Análise Léxica ---")
        tokens_log, token_stream = self.analise_lexica_mod.executarAnaliseLexica(
            self.nome_arquivo_fonte
        )
        if self.erro_handler.tem_erros_lexicos or not token_stream:
            self.logger.error("Compilação interrompida: erros léxicos.")
            return False
 
        # ── Fase 2: Análise Sintática ───────────────────────────────────
        self.logger.info("--- FASE: Análise Sintática ---")
        ast = self.analise_sintatica_mod.executarAnaliseSintatica(token_stream)
        if self.erro_handler.tem_erros_sintaticos or not ast:
            self.logger.error("Compilação interrompida: erros sintáticos.")
            return False
 
        # Exportar AST (opcional)
        self.analise_sintatica_mod.exportarAST_DOT(ast, base + ".dot")
        self.analise_sintatica_mod.exportarAST_SVG(base + ".dot", base + ".svg")
 
        # ── Fase 3: Análise Semântica ───────────────────────────────────
        self.logger.info("--- FASE: Análise Semântica ---")
        ast_anotada = self.analise_semantica_mod.executarAnaliseSemantica(ast)
        if self.erro_handler.tem_erros_semanticos or not ast_anotada:
            self.logger.error("Compilação interrompida: erros semânticos.")
            return False
 
        # ── Fase 4: Transpilação para C ─────────────────────────────────
        self.logger.info("--- FASE: Transpilação para C ---")
        codigo_c = self.transpilador_c_mod.transpilar(ast_anotada, base)
        if not codigo_c:
            self.logger.error("Compilação interrompida: erro na transpilação para C.")
            return False
 
        self.logger.info(f"Código C gerado com sucesso em: {base}.c")
        self.logger.info("--- Compilação concluída com sucesso! ---")
        return True
