# geracao_tac.py
import logging
from erro import Erro
from miniportugolParser import miniportugolParser

class GeracaoTAC:
    def __init__(self, erro_handler: Erro):
        self.erro_handler = erro_handler
        self.logger = logging.getLogger(self.__class__.__name__)
        self.codigo_tac = []
        self.contador_temporarias = 0

    def _nova_temporaria(self) -> str:
        temp_nome = f"t{self.contador_temporarias}"
        self.contador_temporarias += 1
        return temp_nome

    def _gerar_tac_expr_recursivo(self, expr_node_ctx) -> str:
        node_text_for_log = expr_node_ctx.getText() if expr_node_ctx and hasattr(expr_node_ctx, 'getText') else 'CTX_EXPR_INVALIDO'
        # Removido o log INFO inicial daqui para reduzir verbosidade, logs de casos específicos são mais úteis.
        # self.logger.info(f"GER_TAC_EXPR: Entrando para '{node_text_for_log}', tipo de nó: {type(expr_node_ctx)}")

        if isinstance(expr_node_ctx, miniportugolParser.NUMEROContext):
            val = expr_node_ctx.INT().getText()
            self.logger.info(f"GER_TAC_EXPR: NUMERO literal: {val}")
            return val

        if isinstance(expr_node_ctx, miniportugolParser.STRINGContext):
            val = expr_node_ctx.STRING().getText()
            self.logger.info(f"GER_TAC_EXPR: STRING literal: {val}")
            return val

        if isinstance(expr_node_ctx, miniportugolParser.VARIAVELContext):
            val = expr_node_ctx.ID().getText()
            self.logger.info(f"GER_TAC_EXPR: VARIAVEL: {val}")
            return val

        if isinstance(expr_node_ctx, miniportugolParser.PARENTESESContext):
            self.logger.info(f"GER_TAC_EXPR: PARENTESES, processando expr interna '{expr_node_ctx.expr().getText()}'...")
            return self._gerar_tac_expr_recursivo(expr_node_ctx.expr())

        if isinstance(expr_node_ctx, miniportugolParser.TermoContext) or isinstance(expr_node_ctx, miniportugolParser.ExprContext):
            children = expr_node_ctx.children
            operando_esq_ctx = children[0]
            operando_esq_nome = self._gerar_tac_expr_recursivo(operando_esq_ctx)

            num_operacoes = (len(children) - 1) // 2
            for i in range(num_operacoes):
                operador_node = children[i * 2 + 1]
                operando_dir_ctx = children[i * 2 + 2]
                operador = operador_node.getText()
                operando_dir_nome = self._gerar_tac_expr_recursivo(operando_dir_ctx)
                
                if operando_esq_nome.startswith("ERRO_") or operando_dir_nome.startswith("ERRO_"):
                    self.logger.error(f"GER_TAC_EXPR (op): Erro em um dos operandos para '{operador_node.getText()}' - Esq: {operando_esq_nome}, Dir: {operando_dir_nome}")
                    # Se um operando já é um erro, o resultado da expressão inteira é um erro.
                    # Retornar um erro específico ajuda a não gerar mais TAC para esta subárvore.
                    return "ERRO_TAC_OPERAND" 
                
                temp_dest = self._nova_temporaria()
                self.codigo_tac.append(f"{temp_dest} := {operando_esq_nome} {operador} {operando_dir_nome}")
                self.logger.info(f"GER_TAC_EXPR (op): {temp_dest} := {operando_esq_nome} {operador} {operando_dir_nome}")
                operando_esq_nome = temp_dest
            return operando_esq_nome

        if isinstance(expr_node_ctx, miniportugolParser.FatorContext):
            if expr_node_ctx.getChildCount() == 1:
                return self._gerar_tac_expr_recursivo(expr_node_ctx.getChild(0))

        self.logger.error(f"GER_TAC_EXPR: Tipo de nó de expressão não suportado para TAC: {type(expr_node_ctx)} com texto '{node_text_for_log}'")
        self.erro_handler.registrar_erro("Gerador TAC", 
                                         expr_node_ctx.start.line if expr_node_ctx else 0, 
                                         expr_node_ctx.start.column + 1 if expr_node_ctx else 0,
                                         f"Tipo de expressão não suportado para TAC: {type(expr_node_ctx)}.", "TAC")
        return "ERRO_TAC_EXPR_TYPE"

    def gerarCodigoTAC(self, ast_validada):
        self.logger.info("Iniciando geração de Código de Três Endereços (TAC)...")
        if not ast_validada or self.erro_handler.houve_erro_fatal():
            self.logger.error("AST validada não fornecida ou erros anteriores impedem geração de TAC.")
            return None
        self.codigo_tac = []
        self.contador_temporarias = 0

        try:
            for lista_ctx in ast_validada.lista_comandos():
                # Cada lista_ctx corresponde a uma única regra `lista_comandos` (que contém um dos comandos: escreva, ler, se, enquanto, definir)
                self.logger.info(f"GER_TAC_STMT_DEBUG: Processando lista_comandos. Tipo: {type(lista_ctx)}")

                # comando_ler
                if lista_ctx.comando_ler() is not None:
                    atual = lista_ctx.comando_ler()
                    var_nome = atual.ID().getText()
                    self.codigo_tac.append(f"INPUT {var_nome}")
                    self.logger.info(f"TAC: INPUT {var_nome}")
                    continue

                # comando_escreva
                if lista_ctx.comando_escreva() is not None:
                    atual = lista_ctx.comando_escreva()
                    expr_node = atual.expr()
                    if expr_node is None:
                        self.logger.error(f"TAC: Estrutura inválida para ESCREVA: {atual.getText()}")
                        self.erro_handler.registrar_erro("Gerador TAC", atual.start.line, atual.start.column + 1, "Estrutura interna do ESCREVA inválida para TAC.", "TAC")
                    else:
                        val_expr_tac = self._gerar_tac_expr_recursivo(expr_node)
                        if val_expr_tac.startswith("ERRO_"):
                            self.logger.error(f"TAC: Erro ao gerar TAC para expressão em ESCREVA: {expr_node.getText()}")
                        else:
                            self.codigo_tac.append(f"PRINT {val_expr_tac}")
                            self.logger.info(f"TAC: PRINT {val_expr_tac}")
                    continue

                # comando_definir
                if lista_ctx.comando_definir() is not None:
                    atual = lista_ctx.comando_definir()
                    var_nome = atual.ID().getText()
                    exprs = atual.expr()
                    if not isinstance(exprs, list):
                        exprs = [exprs] if exprs is not None else []
                    expr_node_atribuicao = exprs[0] if len(exprs) > 0 else None
                    if expr_node_atribuicao is None:
                        self.logger.error(f"TAC: Atribuição sem expressão em DEFINIR: {atual.getText()}")
                    else:
                        val_expr_tac = self._gerar_tac_expr_recursivo(expr_node_atribuicao)
                        if val_expr_tac.startswith("ERRO_"):
                            self.logger.error(f"TAC: Erro ao gerar TAC para expressão em DEFINIR {var_nome}: {expr_node_atribuicao.getText()}")
                        else:
                            self.codigo_tac.append(f"{var_nome} := {val_expr_tac}")
                            self.logger.info(f"TAC: {var_nome} := {val_expr_tac}")
                    continue

                # Outros comandos não implementados (se, enquanto, etc.)
                self.logger.warning(f"Geração TAC não implementada para lista_comandos (tipo): {type(lista_ctx)} com texto '{lista_ctx.getText() if hasattr(lista_ctx, 'getText') else 'N/A'}'")
        
        except Exception as e:
            self.erro_handler.registrar_erro("Gerador TAC", 0, 0, f"Erro inesperado na geração TAC: {e}", "TAC")
            self.logger.exception("Detalhes da exceção na geração TAC:")
            return None

        if not self.erro_handler.tem_erros_tac:
            self.logger.info("Geração de TAC concluída.")
        else:
            self.logger.error("Geração de TAC encontrou erros.")
        
        self.logger.info("--- Código TAC Gerado ---")
        if not self.codigo_tac:
            self.logger.info("  (Nenhum código TAC gerado)")
        else:
            for instrucao_idx, instrucao in enumerate(self.codigo_tac):
                self.logger.info(f"  {instrucao_idx}: {instrucao}")
        self.logger.info("-------------------------")
        
        return self.codigo_tac