# analise_semantica.py
import logging
from antlr4 import ParseTreeWalker
from miniportugolParser import miniportugolParser
from miniportugolListener import miniportugolListener
from erro import Erro

class miniportugolSemanticoListenerImpl(miniportugolListener):
    # ... (init, _registrar_variavel_declarada, _verificar_uso_variavel como antes) ...
    def __init__(self, erro_handler: Erro):
        self.erro_handler = erro_handler
        self.logger = logging.getLogger(self.__class__.__name__)
        self.escopo_atual = {} 
        self.variaveis_declaradas_globalmente = set()
        self.ast_anotada = None

    def _registrar_variavel_declarada(self, nome_var: str, tipo_var: str, rule_node_ctx, id_symbol=None):
        id_node_symbol = id_symbol
        if id_node_symbol is None and hasattr(rule_node_ctx, 'getSymbol'):
            id_node_symbol = rule_node_ctx.getSymbol()
        if id_node_symbol is None and hasattr(rule_node_ctx, 'ID') and callable(rule_node_ctx.ID):
            ids = rule_node_ctx.ID()
            if isinstance(ids, list):
                id_node_symbol = ids[0].getSymbol() if ids else None
            elif ids:
                id_node_symbol = ids.getSymbol()

        line = id_node_symbol.line if id_node_symbol else rule_node_ctx.start.line
        column = (id_node_symbol.column + 1) if id_node_symbol else (rule_node_ctx.start.column + 1)

        self.logger.info(f"Variável '{nome_var}' (tipo: {tipo_var}) definida/declarada na linha {line}, coluna {column}.")
        self.variaveis_declaradas_globalmente.add(nome_var)
        self.escopo_atual[nome_var] = {
            "linha": line,
            "coluna": column,
            "usada": False,
            "type_name": tipo_var
        }
        if id_node_symbol:
             id_node_symbol.type_name = tipo_var


    def _verificar_uso_variavel(self, nome_var: str, id_symbol):
        line = id_symbol.line
        column = id_symbol.column + 1
        if nome_var not in self.escopo_atual:
            msg = f"Variável '{nome_var}' usada antes de ser definida/declarada."
            self.erro_handler.registrar_erro("Analisador Semântico", line, column, msg, tipo_erro="SEMANTICO")
            return None 
        
        var_info = self.escopo_atual[nome_var]
        var_info["usada"] = True 
        self.logger.info(f"Variável '{nome_var}' (tipo: {var_info['type_name']}) usada na linha {line}, coluna {column}.")
        return var_info["type_name"]

    def _mapear_tipo_declaracao(self, tipo_decl: str) -> str:
        if tipo_decl == "INT":
            return "NUMERO"
        if tipo_decl == "String":
            return "STRING"
        return "ERRO_TIPO"

    def exitDeclaracao_variavel(self, ctx: miniportugolParser.Declaracao_variavelContext):
        tipo_decl = ctx.tipos_variaveis().getText() if ctx.tipos_variaveis() else ""
        tipo_var = self._mapear_tipo_declaracao(tipo_decl)
        if tipo_var == "ERRO_TIPO":
            self.erro_handler.registrar_erro(
                "Analisador Semântico",
                ctx.start.line,
                ctx.start.column + 1,
                f"Tipo de declaração inválido: '{tipo_decl}'.",
                tipo_erro="SEMANTICO",
            )
            return

        ids = ctx.ID()
        if not isinstance(ids, list):
            ids = [ids]

        for id_token in ids:
            nome_var = id_token.getText()
            if nome_var in self.escopo_atual:
                id_symbol = id_token.getSymbol()
                self.erro_handler.registrar_erro(
                    "Analisador Semântico",
                    id_symbol.line,
                    id_symbol.column + 1,
                    f"Variável '{nome_var}' já foi declarada anteriormente.",
                    tipo_erro="SEMANTICO",
                )
                continue
            self._registrar_variavel_declarada(nome_var, tipo_var, ctx, id_token.getSymbol())

    def exitNUMERO(self, ctx: miniportugolParser.NUMEROContext):
        ctx.type_name = "NUMERO"
        self.logger.info(f"EXIT_NUMERO: ctx ID: {id(ctx)}, Texto: '{ctx.getText()}', Tipo definido: {ctx.type_name}")

    def exitSTRING(self, ctx: miniportugolParser.STRINGContext):
        ctx.type_name = "STRING"
        self.logger.info(f"EXIT_STRING: ctx ID: {id(ctx)}, Texto: '{ctx.getText()}', Tipo definido: {ctx.type_name}")

    def exitVARIAVEL(self, ctx: miniportugolParser.VARIAVELContext):
        nome_var = ctx.ID().getText()
        id_symbol = ctx.ID().getSymbol()
        tipo_var = self._verificar_uso_variavel(nome_var, id_symbol)
        ctx.type_name = tipo_var if tipo_var else "ERRO_TIPO"
        if id_symbol and tipo_var:
            id_symbol.type_name = ctx.type_name
        self.logger.info(f"EXIT_VARIAVEL: ctx ID: {id(ctx)}, Texto: '{nome_var}', Tipo obtido: {ctx.type_name}")

    def exitPARENTESES(self, ctx: miniportugolParser.PARENTESESContext):
        self.logger.info(f"EXIT_PARENTESES: Entrando para '{ctx.getText()}'. ctx ID: {id(ctx)}.")
        inner_expr_ctx = ctx.expr()
        if hasattr(inner_expr_ctx, 'type_name'):
            ctx.type_name = inner_expr_ctx.type_name
            self.logger.info(f"EXIT_PARENTESES: Tipo propagado de expr interna: {ctx.type_name}")
        else:
            self.logger.error(f"EXIT_PARENTESES: Expressão interna de '{ctx.getText()}' não tem 'type_name'.")
            ctx.type_name = "ERRO_TIPO"
        self.logger.info(f"EXIT_PARENTESES: Texto: '{ctx.getText()}', Tipo final: {ctx.type_name}")

    def exitTermo(self, ctx: miniportugolParser.TermoContext):
        self.logger.info(f"EXIT_TERM: Entrando para Termo '{ctx.getText()}'. ctx ID: {id(ctx)}.")
        current_type = "ERRO_TIPO"
        primeiro_fator = ctx.fator(0)
        if primeiro_fator:
            self.logger.info(f"EXIT_TERM: Acessando primeiro_fator '{primeiro_fator.getText()}' com ID: {id(primeiro_fator)}")
            if hasattr(primeiro_fator, 'type_name'):
                current_type = primeiro_fator.type_name
                self.logger.info(f"EXIT_TERM: primeiro_fator tinha 'type_name': {current_type}")
            else:
                self.logger.error(f"EXIT_TERM: ERRO DE PROPAGAÇÃO! Primeiro fator de Termo '{ctx.getText()}' (texto: '{primeiro_fator.getText()}') NÃO tem 'type_name'.")
        else:
            self.logger.error(f"EXIT_TERM: ERRO ESTRUTURAL! Termo '{ctx.getText()}' não tem primeiro fator ctx.fator(0).")

        num_factors = len(ctx.fator())
        if num_factors > 1 and current_type != "ERRO_TIPO" and not current_type.startswith("ERRO_"):
            for i in range(num_factors - 1):
                op_node = ctx.getChild(i * 2 + 1); op_text = op_node.getText()
                right_operand_ctx = ctx.fator(i + 1)
                right_operand_type = "ERRO_TIPO"
                if hasattr(right_operand_ctx, 'type_name'):
                    right_operand_type = right_operand_ctx.type_name
                else:
                    self.logger.error(f"EXIT_TERM: ERRO DE PROPAGAÇÃO! Fator direito (índice {i+1}, texto: '{right_operand_ctx.getText()}') de Termo '{ctx.getText()}' não tem 'type_name'.")
                if right_operand_type == "ERRO_TIPO" or right_operand_type.startswith("ERRO_"):
                    current_type = "ERRO_TIPO"
                    break
                if op_text in ['*', '/']:

                    # Verificação de divisão por zero
                    if op_text == '/':
                        if right_operand_ctx.getText() == "0":
                            msg = "Divisão por zero detectada."
                            self.erro_handler.registrar_erro(
                                "Analisador Semântico",
                                op_node.symbol.line,
                                op_node.symbol.column + 1,
                                msg,
                                "SEMANTICO"
                            )
                            current_type = "ERRO_TIPO"
                            break

                    if current_type == "NUMERO" and right_operand_type == "NUMERO":
                        current_type = "NUMERO"
                    else:
                        msg = f"Operador '{op_text}' requer operandos numéricos. Obtidos: {current_type} e {right_operand_type}."
                        self.erro_handler.registrar_erro("Analisador Semântico", op_node.symbol.line, op_node.symbol.column + 1, msg, "SEMANTICO")
                        current_type = "ERRO_TIPO"
                        break
        ctx.type_name = current_type
        self.logger.info(f"EXIT_TERM: Tipo final inferido para Termo '{ctx.getText()}': {ctx.type_name}")


    def exitExpr(self, ctx: miniportugolParser.ExprContext):
        self.logger.info(f"EXIT_EXPR: Entrando para Expr '{ctx.getText()}'. ctx ID: {id(ctx)}.")
        current_type = "ERRO_TIPO"
        primeiro_termo = ctx.termo(0)
        if primeiro_termo:
            self.logger.info(f"EXIT_EXPR: Acessando primeiro_termo '{primeiro_termo.getText()}' com ID: {id(primeiro_termo)}")
            if hasattr(primeiro_termo, 'type_name'): current_type = primeiro_termo.type_name; self.logger.info(f"EXIT_EXPR: primeiro_termo tinha 'type_name': {current_type}")
            else: self.logger.error(f"EXIT_EXPR: ERRO DE PROPAGAÇÃO! Primeiro termo de Expr '{ctx.getText()}' (texto: '{primeiro_termo.getText()}') NÃO tem 'type_name'.")
        else: self.logger.error(f"EXIT_EXPR: ERRO ESTRUTURAL! Expr '{ctx.getText()}' não tem primeiro termo ctx.termo(0).")

        num_terms = len(ctx.termo())
        if num_terms > 1 and current_type != "ERRO_TIPO" and not current_type.startswith("ERRO_"): 
            for i in range(num_terms - 1):
                op_node = ctx.getChild(i * 2 + 1); op_text = op_node.getText()
                right_operand_ctx = ctx.termo(i + 1)
                right_operand_type = "ERRO_TIPO" 
                if hasattr(right_operand_ctx, 'type_name'): right_operand_type = right_operand_ctx.type_name
                else: self.logger.error(f"EXIT_EXPR: ERRO DE PROPAGAÇÃO! Termo direito (índice {i+1}, texto: '{right_operand_ctx.getText()}') de Expr '{ctx.getText()}' não tem 'type_name'.")
                if right_operand_type == "ERRO_TIPO" or right_operand_type.startswith("ERRO_"): current_type = "ERRO_TIPO"; break
                if op_text in ['+', '-']:
                    if current_type == "NUMERO" and right_operand_type == "NUMERO": current_type = "NUMERO"
                    else: msg = (f"Operador '{op_text}' requer operandos numéricos. Obtidos: {current_type} e {right_operand_type}."); self.erro_handler.registrar_erro("Analisador Semântico", op_node.symbol.line, op_node.symbol.column + 1, msg, "SEMANTICO"); current_type = "ERRO_TIPO"; break
        ctx.type_name = current_type
        self.logger.info(f"EXIT_EXPR: Tipo final inferido para Expr '{ctx.getText()}': {ctx.type_name}")

    # --- Métodos de Statement ---
    def exitComando_definir(self, ctx: miniportugolParser.Comando_definirContext):
        ids = ctx.ID()
        if not isinstance(ids, list):
            ids = [ids]
        exprs = ctx.expr()
        if exprs is None:
            exprs = []
        elif not isinstance(exprs, list):
            exprs = [exprs]
        for i, id_token in enumerate(ids):
            nome_var = id_token.getText()
            id_symbol = id_token.getSymbol()
            expr_node = exprs[i] if i < len(exprs) else None
            tipo_expr = expr_node.type_name if expr_node is not None and hasattr(expr_node, 'type_name') else "ERRO_TIPO"
            self.logger.info(f"Analisando semanticamente: DEFINIR {nome_var} = [expr tipo: {tipo_expr}]")
            if tipo_expr.startswith("ERRO_"):
                if expr_node is not None:
                    self.erro_handler.registrar_erro("Analisador Semântico", expr_node.start.line, expr_node.start.column + 1, f"Expressão no lado direito de DEFINIR para '{nome_var}' contém erro de tipo ou tipo não pôde ser determinado.", "SEMANTICO")
                continue

            if nome_var not in self.escopo_atual:
                self.erro_handler.registrar_erro(
                    "Analisador Semântico",
                    id_symbol.line,
                    id_symbol.column + 1,
                    f"Variável '{nome_var}' usada em atribuição antes de ser declarada. Declare-a com INT ou String antes de atribuir.",
                    tipo_erro="SEMANTICO",
                )
                continue

            tipo_esperado = self.escopo_atual[nome_var]['type_name']
            if tipo_esperado != tipo_expr:
                self.erro_handler.registrar_erro(
                    "Analisador Semântico",
                    id_symbol.line,
                    id_symbol.column + 1,
                    f"Atribuição incompatível para '{nome_var}': esperado {tipo_esperado}, obtido {tipo_expr}.",
                    tipo_erro="SEMANTICO",
                )
                continue

            self.logger.info(f"Variável '{nome_var}' está sendo reatribuída. Tipo mantido: {tipo_esperado}.")
            self.escopo_atual[nome_var]["usada_como_alvo"] = True

    def exitComando_ler(self, ctx: miniportugolParser.Comando_lerContext):
        nome_var = ctx.ID().getText()
        tipo_input = "NUMERO"
        self.logger.info(f"Analisando semanticamente: LEIA {nome_var} (será tipo: {tipo_input})")
        if nome_var in self.escopo_atual:
            self.logger.info(f"Variável '{nome_var}' (para LEIA) está sendo reusada/reatribuída.")
            self.escopo_atual[nome_var]['type_name'] = tipo_input
        else:
            self._registrar_variavel_declarada(nome_var, tipo_input, ctx)
        if nome_var in self.escopo_atual:
            self.escopo_atual[nome_var]["usada_como_alvo"] = True

    def exitComando_escreva(self, ctx: miniportugolParser.Comando_escrevaContext):
        self.logger.info(f"DEBUG_PRINT: Entrando em exitComando_escreva. Tipo do ctx: {type(ctx)}, ID do ctx: {id(ctx)}")
        expr_node = ctx.expr()
        if expr_node is None:
            self.logger.error(f"DEBUG_PRINT CRITICAL: Estrutura do comando ESCREVA inválida para '{ctx.getText()}'.")
            self.erro_handler.registrar_erro("Analisador Semântico", ctx.start.line, ctx.start.column + 1, "Falha interna: Estrutura do comando ESCREVA.", "SEMANTICO")
            return
        tipo_expr_item = expr_node.type_name if hasattr(expr_node, 'type_name') else "ERRO_TIPO"
        self.logger.info(f"DEBUG_PRINT: Expressão '{expr_node.getText()}' (ID: {id(expr_node)}) tem 'type_name': {tipo_expr_item}")
        self.logger.info(f"  Item para ESCREVA: '{expr_node.getText()}', Tipo inferido FINAL: {tipo_expr_item}")
        if tipo_expr_item.startswith("ERRO_"):
            self.erro_handler.registrar_erro("Analisador Semântico", expr_node.start.line, expr_node.start.column + 1, f"Expressão '{expr_node.getText()}' no comando ESCREVA contém erro de tipo ou tipo não pôde ser determinado ({tipo_expr_item}).", "SEMANTICO")

    def exitProgram(self, ctx:miniportugolParser.ProgramContext):
        self.logger.info("--- Verificação Final Semântica ---")
        for nome_var, info_var in self.escopo_atual.items():
            if not info_var["usada"] and not info_var.get("usada_como_alvo", False):
                msg = f"Variável '{nome_var}' declarada na linha {info_var['linha']} mas seu valor nunca é lido/utilizado."
                self.erro_handler.registrar_erro("Analisador Semântico", info_var['linha'], info_var['coluna'], msg, tipo_erro="AVISO_SEMANTICO")
            elif not info_var["usada"] and info_var.get("usada_como_alvo", False):
                msg = f"Valor da variável '{nome_var}' (definida na linha {info_var['linha']}) nunca é lido/utilizado."
                self.erro_handler.registrar_erro("Analisador Semântico", info_var['linha'], info_var['coluna'], msg, tipo_erro="AVISO_SEMANTICO")
        self.logger.info("Análise semântica concluída (com possíveis avisos/erros).")
        self.ast_anotada = ctx

# --- Classe AnaliseSemantica (Wrapper) ---
class AnaliseSemantica:
    def __init__(self, erro_handler: Erro):
        self.erro_handler = erro_handler
        self.logger = logging.getLogger(self.__class__.__name__)
        self.ast_anotada = None
    def executarAnaliseSemantica(self, ast_parser):
        self.logger.info("Iniciando análise semântica...")
        if not ast_parser: self.logger.error("AST não fornecida pelo parser. Análise semântica não pode prosseguir."); return None
        if self.erro_handler.houve_erro_fatal(): self.logger.warning("Erros fatais detectados em fases anteriores. Análise semântica pulada."); return ast_parser 
        try:
            listener_semantico = miniportugolSemanticoListenerImpl(self.erro_handler)
            walker = ParseTreeWalker()
            walker.walk(listener_semantico, ast_parser) 
            self.ast_anotada = listener_semantico.ast_anotada 
            if not self.erro_handler.tem_erros_semanticos: self.logger.info("Análise semântica concluída com sucesso (sem erros fatais semânticos).")
            else: self.logger.error("Análise semântica encontrou ERROS.")
            return self.ast_anotada 
        except Exception as e:
            self.erro_handler.registrar_erro("Analisador Semântico", 0, 0, f"Erro inesperado e crítico na análise semântica: {e}", tipo_erro="SEMANTICO")
            self.logger.exception("Detalhes da exceção crítica na análise semântica:")
            return ast_parser