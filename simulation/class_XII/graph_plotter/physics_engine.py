from __future__ import annotations

import numpy as np
import sympy as sp
from scipy import constants as scipy_constants
from scipy.integrate import cumulative_trapezoid, solve_ivp
from sympy.core.function import AppliedUndef

from typing import Any, Sequence
from enum import Enum, auto
from dataclasses import dataclass, field

from .core import (
    AnalysisEngine,
    AssumptionRecord,
    AssumptionsEngine,
    COMMAND_NAMES,
    EventEngine,
    EventSummary,
    GLOBAL_CONSTANTS,
    KEYWORDS,
    NUMERICAL_SETTING_NAMES,
    NumericalControls,
    OptimizationEngine,
    TYPE_NAMES,
    TransformationEngine,
    function_registry,
)

GLOBAL_FUNCTIONS: dict[str, Any] = {
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
    "asin": sp.asin,
    "acos": sp.acos,
    "atan": sp.atan,
    "sinh": sp.sinh,
    "cosh": sp.cosh,
    "tanh": sp.tanh,
    "exp": sp.exp,
    "log": sp.log,
    "sqrt": sp.sqrt,
    "abs": sp.Abs,
    "re": sp.re,
    "im": sp.im,
    "conj": sp.conjugate,
}

EXAMPLE_SCRIPTS: dict[str, str] = {
    "Polynomial Plot": (
        "x : real\n"
        "f(x) = x^3 - 6*x^2 + 4*x + 12\n"
        "x in [-2, 6]\n"
        "find roots\n"
        "find extrema\n"
        "plot f(x)\n"
    ),
    "Hyperbolic Blend": (
        "x : real\n"
        "f(x) = sinh(x/3) - cosh(x/5) + tanh(2*x)\n"
        "x in [0.1, 4]\n"
        "find extrema\n"
        "plot f(x)\n"
        "plot derivative of f(x)\n"
    ),
    "Inverse Hyperbolic": (
        "x : real\n"
        "x in [-0.95, 0.95]\n"
        "g(x) = asinh(2*x) + atanh(x)\n"
        "plot g(x)\n"
    ),
    "Algebraic Solve": (
        "x : real\n"
        "x^3 - 7*x + 6 = 0\n"
        "x in [-4, 4]\n"
        "solve\n"
        "find roots\n"
    ),
    "Harmonic Oscillator": (
        "t : real\n"
        "k = 4\n"
        "x0 = 1\n"
        "v0 = 0\n"
        "dt = 0.02\n"
        "d2x/dt2 + k*x = 0\n"
        "t in [0, 12]\n"
        "simulate\n"
        "plot x\n"
        "plot phase space\n"
        "stop when x = 0\n"
    ),
    "Parametric Orbit": (
        "t : real\n"
        "x = cos(t)\n"
        "y = sin(t)\n"
        "t in [0, 6.28318530718]\n"
        "plot parametric\n"
    ),
    "Implicit Circle": (
        "x : real\n"
        "y : real\n"
        "x in [-1.5, 1.5]\n"
        "y in [-1.5, 1.5]\n"
        "x^2 + y^2 = 1\n"
        "plot implicit\n"
    ),
    "Surface Bowl": (
        "x : real\n"
        "y : real\n"
        "z : real\n"
        "x in [-3, 3]\n"
        "y in [-3, 3]\n"
        "z = sin(x) * cos(y)\n"
        "plot z\n"
    ),
    "Implicit Sphere": (
        "x : real\n"
        "y : real\n"
        "z : real\n"
        "x in [-1.5, 1.5]\n"
        "y in [-1.5, 1.5]\n"
        "z in [-1.5, 1.5]\n"
        "x^2 + y^2 + z^2 = 1\n"
        "plot implicit\n"
    ),
    "Toroidal Surface": (
        "theta : real\n"
        "phi : real\n"
        "R = 3\n"
        "r = 1\n"
        "x = (R + r*cos(theta)) * cos(phi)\n"
        "y = (R + r*cos(theta)) * sin(phi)\n"
        "z = r * sin(theta)\n"
        "rho = 1 + 0.5*cos(theta)\n"
        "U = -sin(phi)\n"
        "V = cos(phi)\n"
        "W = 0\n"
        "theta in [0, 6.28318530718]\n"
        "phi in [0, 6.28318530718]\n"
        "plot surface color rho\n"
        "plot vector field\n"
    ),
    "Phase System": (
        "t : real\n"
        "x0 = 1\n"
        "y0 = 0\n"
        "dx/dt = y\n"
        "dy/dt = -x\n"
        "t in [0, 25]\n"
        "simulate\n"
        "plot x\n"
        "plot y\n"
        "plot phase space\n"
        "plot vector field\n"
    ),
    "Complex Analysis": (
        "t : real\n"
        "f(t) = exp(i*t) * (1 + 0.2*cos(6*t))\n"
        "t in [0, 12.56637061436]\n"
        "plot f(t)\n"
        "plot real part of f(t)\n"
        "plot imaginary part of f(t)\n"
        "plot magnitude of f(t)\n"
        "plot phase of f(t)\n"
    ),
}


class ScriptError(Exception):
    pass


class LexerError(ScriptError):
    pass


class ParserError(ScriptError):
    pass


class InterpreterError(ScriptError):
    pass


class SolverError(ScriptError):
    pass


class TokenKind(Enum):
    EOF = auto()
    NEWLINE = auto()
    NUMBER = auto()
    IDENTIFIER = auto()
    KEYWORD = auto()
    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    CARET = auto()
    EQUAL = auto()
    COLON = auto()
    COMMA = auto()
    LPAREN = auto()
    RPAREN = auto()
    LBRACKET = auto()
    RBRACKET = auto()
    PRIME = auto()
    GREATER = auto()
    GREATER_EQUAL = auto()
    LESS = auto()
    LESS_EQUAL = auto()


@dataclass(slots=True)
class Token:
    kind: TokenKind
    value: str
    line: int
    column: int

    def describe(self) -> str:
        return f"{self.line}:{self.column} {self.kind.name:<14} {self.value}"


class Lexer:
    def __init__(self, source: str) -> None:
        self._source = source.replace("\r\n", "\n").replace("\r", "\n")
        self._length = len(self._source)
        self._index = 0
        self._line = 1
        self._column = 1

    def tokenize(self) -> list[Token]:
        tokens: list[Token] = []
        while self._index < self._length:
            ch = self._peek()
            if ch in {" ", "\t"}:
                self._advance()
                continue
            if ch == "\n" or ch == ";":
                tokens.append(Token(TokenKind.NEWLINE, "\n", self._line, self._column))
                self._advance()
                continue
            if ch == "#":
                self._skip_comment()
                continue
            if ch.isdigit() or (ch == "." and self._peek(1).isdigit()):
                tokens.extend(self._scan_number())
                continue
            if ch.isalpha() or ch == "_":
                tokens.append(self._scan_identifier())
                continue
            if ch == "âˆˆ":
                tokens.append(Token(TokenKind.KEYWORD, "in", self._line, self._column))
                self._advance()
                continue
            if ch == ">":
                line = self._line
                column = self._column
                self._advance()
                if self._peek() == "=":
                    self._advance()
                    tokens.append(Token(TokenKind.GREATER_EQUAL, ">=", line, column))
                else:
                    tokens.append(Token(TokenKind.GREATER, ">", line, column))
                continue
            if ch == "<":
                line = self._line
                column = self._column
                self._advance()
                if self._peek() == "=":
                    self._advance()
                    tokens.append(Token(TokenKind.LESS_EQUAL, "<=", line, column))
                else:
                    tokens.append(Token(TokenKind.LESS, "<", line, column))
                continue
            kind = {
                "+": TokenKind.PLUS,
                "-": TokenKind.MINUS,
                "*": TokenKind.STAR,
                "/": TokenKind.SLASH,
                "^": TokenKind.CARET,
                "=": TokenKind.EQUAL,
                ":": TokenKind.COLON,
                ",": TokenKind.COMMA,
                "(": TokenKind.LPAREN,
                ")": TokenKind.RPAREN,
                "[": TokenKind.LBRACKET,
                "]": TokenKind.RBRACKET,
                "'": TokenKind.PRIME,
            }.get(ch)
            if kind is None:
                raise LexerError(f"Unexpected character '{ch}' at {self._line}:{self._column}.")
            tokens.append(Token(kind, ch, self._line, self._column))
            self._advance()

        tokens.append(Token(TokenKind.EOF, "", self._line, self._column))
        return tokens

    def _scan_number(self) -> list[Token]:
        start_line = self._line
        start_column = self._column
        start_index = self._index

        if self._peek() == ".":
            self._advance()
        else:
            while self._peek().isdigit():
                self._advance()
            if self._peek() == ".":
                self._advance()

        while self._peek().isdigit():
            self._advance()

        if self._peek() in {"e", "E"}:
            exp_index = self._index
            exp_column = self._column
            self._advance()
            if self._peek() in {"+", "-"}:
                self._advance()
            if not self._peek().isdigit():
                self._index = exp_index
                self._column = exp_column
            else:
                while self._peek().isdigit():
                    self._advance()

        value = self._source[start_index:self._index]
        tokens = [Token(TokenKind.NUMBER, value, start_line, start_column)]
        if self._peek() == "i":
            tokens.append(Token(TokenKind.STAR, "*", self._line, self._column))
            tokens.append(Token(TokenKind.IDENTIFIER, "i", self._line, self._column))
            self._advance()
        return tokens

    def _scan_identifier(self) -> Token:
        start_line = self._line
        start_column = self._column
        start_index = self._index
        while self._peek().isalnum() or self._peek() == "_":
            self._advance()
        value = self._source[start_index:self._index]
        if value in {"on", "off", "high", "medium", "low"}:
            return Token(TokenKind.IDENTIFIER, value, start_line, start_column)
        kind = TokenKind.KEYWORD if value in KEYWORDS else TokenKind.IDENTIFIER
        return Token(kind, value, start_line, start_column)

    def _skip_comment(self) -> None:
        while self._index < self._length and self._peek() != "\n":
            self._advance()

    def _peek(self, offset: int = 0) -> str:
        index = self._index + offset
        if 0 <= index < self._length:
            return self._source[index]
        return "\0"

    def _advance(self) -> str:
        ch = self._source[self._index]
        self._index += 1
        if ch == "\n":
            self._line += 1
            self._column = 1
        else:
            self._column += 1
        return ch


class Node:
    pass


class ExpressionNode(Node):
    pass


@dataclass(slots=True)
class NumberNode(ExpressionNode):
    text: str


@dataclass(slots=True)
class VariableNode(ExpressionNode):
    name: str


@dataclass(slots=True)
class UnaryOpNode(ExpressionNode):
    operator: str
    operand: ExpressionNode


@dataclass(slots=True)
class BinaryOpNode(ExpressionNode):
    left: ExpressionNode
    operator: str
    right: ExpressionNode


@dataclass(slots=True)
class FunctionCallNode(ExpressionNode):
    name: str
    arguments: list[ExpressionNode]


@dataclass(slots=True)
class DerivativeNode(ExpressionNode):
    dependent: ExpressionNode
    variable: str | None
    order: int
    source_notation: str


@dataclass(slots=True)
class VariableDeclarationNode(Node):
    name: str
    type_name: str


@dataclass(slots=True)
class AssignmentNode(Node):
    name: str
    expression: ExpressionNode


@dataclass(slots=True)
class FunctionDefinitionNode(Node):
    name: str
    parameters: list[str]
    expression: ExpressionNode


@dataclass(slots=True)
class EquationNode(Node):
    left: ExpressionNode
    right: ExpressionNode


@dataclass(slots=True)
class DomainNode(Node):
    variable: str
    start: ExpressionNode
    end: ExpressionNode


@dataclass(slots=True)
class AssumptionNode(Node):
    name: str
    operator: str
    value: ExpressionNode | str


@dataclass(slots=True)
class CommandNode(Node):
    name: str
    target: ExpressionNode | None = None
    target_type: str = "expression"
    secondary_target: ExpressionNode | None = None
    order: int = 0


@dataclass(slots=True)
class VariablesNode(Node):
    items: list[VariableDeclarationNode] = field(default_factory=list)


@dataclass(slots=True)
class ConstantsNode(Node):
    items: list[AssignmentNode] = field(default_factory=list)


@dataclass(slots=True)
class FunctionsNode(Node):
    items: list[FunctionDefinitionNode] = field(default_factory=list)


@dataclass(slots=True)
class EquationsNode(Node):
    items: list[EquationNode] = field(default_factory=list)


@dataclass(slots=True)
class AssumptionsNode(Node):
    items: list[AssumptionNode] = field(default_factory=list)


@dataclass(slots=True)
class CommandsNode(Node):
    items: list[CommandNode] = field(default_factory=list)


@dataclass(slots=True)
class ProgramNode(Node):
    variables: VariablesNode
    constants: ConstantsNode
    functions: FunctionsNode
    equations: EquationsNode
    domains: list[DomainNode]
    assumptions: AssumptionsNode
    commands: CommandsNode
    statements: list[Node]


class Parser:
    def __init__(self, tokens: Sequence[Token]) -> None:
        self._tokens = list(tokens)
        self._index = 0

    def parse(self) -> ProgramNode:
        variables = VariablesNode()
        constants = ConstantsNode()
        functions = FunctionsNode()
        equations = EquationsNode()
        domains: list[DomainNode] = []
        assumptions = AssumptionsNode()
        commands = CommandsNode()
        statements: list[Node] = []

        while not self._at(TokenKind.EOF):
            self._consume_newlines()
            if self._at(TokenKind.EOF):
                break
            statement = self._parse_statement()
            statements.append(statement)
            if isinstance(statement, VariableDeclarationNode):
                variables.items.append(statement)
            elif isinstance(statement, AssignmentNode):
                constants.items.append(statement)
            elif isinstance(statement, FunctionDefinitionNode):
                functions.items.append(statement)
            elif isinstance(statement, EquationNode):
                equations.items.append(statement)
            elif isinstance(statement, DomainNode):
                domains.append(statement)
            elif isinstance(statement, AssumptionNode):
                assumptions.items.append(statement)
            elif isinstance(statement, CommandNode):
                commands.items.append(statement)
            self._consume_newlines()

        return ProgramNode(
            variables=variables,
            constants=constants,
            functions=functions,
            equations=equations,
            domains=domains,
            assumptions=assumptions,
            commands=commands,
            statements=statements,
        )

    def _parse_statement(self) -> Node:
        if self._at(TokenKind.KEYWORD) and self._current().value in COMMAND_NAMES:
            return self._parse_command()

        if self._at(TokenKind.IDENTIFIER) and self._peek().kind == TokenKind.COLON:
            name = self._advance().value
            self._expect(TokenKind.COLON)
            type_token = self._expect(TokenKind.KEYWORD)
            if type_token.value not in TYPE_NAMES:
                raise ParserError(
                    f"Unknown type '{type_token.value}' at {type_token.line}:{type_token.column}."
                )
            return VariableDeclarationNode(name=name, type_name=type_token.value)

        if self._at(TokenKind.IDENTIFIER) and self._peek().kind == TokenKind.KEYWORD and self._peek().value == "in":
            name = self._advance().value
            self._advance()
            if self._current().kind == TokenKind.LBRACKET:
                self._advance()
                start = self._parse_expression()
                self._expect(TokenKind.COMMA)
                end = self._parse_expression()
                self._expect(TokenKind.RBRACKET)
                return DomainNode(variable=name, start=start, end=end)
            else:
                value_token = self._advance()
                if value_token.kind not in {TokenKind.KEYWORD, TokenKind.IDENTIFIER}:
                    raise ParserError(f"Expected an assumption set after 'in' at {value_token.line}:{value_token.column}.")
                return AssumptionNode(name=name, operator="in", value=value_token.value)

        if self._at(TokenKind.IDENTIFIER) and self._peek().kind in {
            TokenKind.GREATER,
            TokenKind.GREATER_EQUAL,
            TokenKind.LESS,
            TokenKind.LESS_EQUAL,
        }:
            name = self._advance().value
            operator = self._advance().value
            return AssumptionNode(name=name, operator=operator, value=self._parse_expression())

        left = self._parse_expression()
        self._expect(TokenKind.EQUAL)
        right = self._parse_expression()

        if isinstance(left, VariableNode):
            return AssignmentNode(name=left.name, expression=right)
        if isinstance(left, FunctionCallNode) and all(isinstance(arg, VariableNode) for arg in left.arguments):
            return FunctionDefinitionNode(
                name=left.name,
                parameters=[arg.name for arg in left.arguments if isinstance(arg, VariableNode)],
                expression=right,
            )
        return EquationNode(left=left, right=right)

    def _parse_command(self) -> CommandNode:
        token = self._advance()
        if token.value == "plot":
            return self._parse_plot_command()
        if token.value == "find":
            return self._parse_find_command()
        if token.value == "analyze":
            return self._parse_analyze_command()
        if token.value in {"stop", "detect"}:
            return self._parse_event_command(token.value)
        if token.value == "convert":
            return self._parse_convert_command()
        if token.value == "simplify":
            self._consume_optional_word("expression")
            return CommandNode(name="simplify", target_type="expression")
        return CommandNode(name=token.value)

    def _parse_plot_command(self) -> CommandNode:
        if self._at(TokenKind.NEWLINE, TokenKind.EOF):
            return CommandNode(name="plot")

        if self._matches_phrase("parametric"):
            self._advance()
            return CommandNode(name="plot", target_type="parametric")
        if self._matches_word("surface"):
            self._advance()
            target = None
            if self._matches_word("color"):
                self._advance()
                self._consume_optional_word("of")
                target = self._parse_expression()
            return CommandNode(name="plot", target=target, target_type="surface")
        if self._matches_phrase("implicit"):
            self._advance()
            return CommandNode(name="plot", target_type="implicit")
        if self._matches_phrase("vector", "field"):
            self._advance()
            self._advance()
            return CommandNode(name="plot", target_type="vector_field")
        if self._matches_phrase("phase", "space"):
            self._advance()
            self._advance()
            return CommandNode(name="plot", target_type="phase_space")

        if self._matches_word("real"):
            self._advance()
            self._consume_optional_word("part")
            self._consume_optional_word("of")
            return CommandNode(name="plot", target=self._parse_expression(), target_type="real_part")
        if self._matches_word("imaginary"):
            self._advance()
            self._consume_optional_word("part")
            self._consume_optional_word("of")
            return CommandNode(name="plot", target=self._parse_expression(), target_type="imaginary_part")
        if self._matches_word("magnitude"):
            self._advance()
            self._consume_optional_word("of")
            return CommandNode(name="plot", target=self._parse_expression(), target_type="magnitude")
        if self._matches_word("phase"):
            self._advance()
            self._consume_optional_word("of")
            return CommandNode(name="plot", target=self._parse_expression(), target_type="phase")

        order_words = {"first": 1, "second": 2, "third": 3, "fourth": 4}
        if self._current().value in order_words and self._peek().value == "derivative":
            order = order_words[self._advance().value]
            self._advance()
            self._consume_optional_word("of")
            return CommandNode(name="plot", target=self._parse_expression(), target_type="derivative", order=order)
        if self._matches_word("derivative"):
            self._advance()
            self._consume_optional_word("of")
            return CommandNode(name="plot", target=self._parse_expression(), target_type="derivative", order=1)
        if self._matches_word("integral"):
            self._advance()
            self._consume_optional_word("of")
            return CommandNode(name="plot", target=self._parse_expression(), target_type="integral", order=1)

        return CommandNode(name="plot", target=self._parse_expression(), target_type="expression")

    def _parse_find_command(self) -> CommandNode:
        current = self._current()
        if current.value not in {"roots", "extrema", "period"}:
            raise ParserError(f"Unsupported find target '{current.value}' at {current.line}:{current.column}.")
        self._advance()
        return CommandNode(name="find", target_type=current.value)

    def _parse_analyze_command(self) -> CommandNode:
        if self._matches_word("system"):
            self._advance()
            return CommandNode(name="analyze", target_type="system")
        if self._at(TokenKind.NEWLINE, TokenKind.EOF):
            return CommandNode(name="analyze", target_type="system")
        return CommandNode(name="analyze", target=self._parse_expression(), target_type="expression")

    def _parse_event_command(self, name: str) -> CommandNode:
        if not self._matches_word("when"):
            token = self._current()
            raise ParserError(f"Expected 'when' after '{name}' at {token.line}:{token.column}.")
        self._advance()
        expression = self._parse_expression()
        if self._matches_word("crosses"):
            self._advance()
            if self._at(TokenKind.NUMBER) and self._current().value == "0":
                self._advance()
            return CommandNode(name=name, target=expression, target_type="crosses_zero")
        self._expect(TokenKind.EQUAL)
        rhs = self._parse_expression()
        return CommandNode(name=name, target=BinaryOpNode(expression, "-", rhs), target_type="event_zero")

    def _parse_convert_command(self) -> CommandNode:
        if not self._matches_word("to"):
            token = self._current()
            raise ParserError(f"Expected 'to' after 'convert' at {token.line}:{token.column}.")
        self._advance()
        if self._matches_word("polar"):
            self._advance()
            return CommandNode(name="convert", target_type="polar")
        if self._matches_word("matrix"):
            self._advance()
            self._consume_optional_word("form")
            return CommandNode(name="convert", target_type="matrix_form")
        if self._matches_word("state"):
            self._advance()
            if self._at(TokenKind.MINUS):
                self._advance()
            if not self._matches_word("space"):
                token = self._current()
                raise ParserError(f"Expected 'space' after 'state' at {token.line}:{token.column}.")
            self._advance()
            return CommandNode(name="convert", target_type="state_space")
        token = self._current()
        raise ParserError(f"Unsupported conversion target '{token.value}' at {token.line}:{token.column}.")

    def _parse_expression(self) -> ExpressionNode:
        return self._parse_sum()

    def _parse_sum(self) -> ExpressionNode:
        node = self._parse_product()
        while self._at(TokenKind.PLUS, TokenKind.MINUS):
            operator = self._advance().value
            node = BinaryOpNode(node, operator, self._parse_product())
        return node

    def _parse_product(self) -> ExpressionNode:
        node = self._parse_power()
        while True:
            if self._at(TokenKind.STAR, TokenKind.SLASH):
                operator = self._advance().value
                node = BinaryOpNode(node, operator, self._parse_power())
                continue
            if self._starts_implicit_term():
                node = BinaryOpNode(node, "*", self._parse_power())
                continue
            break
        return node

    def _parse_power(self) -> ExpressionNode:
        node = self._parse_unary()
        if self._at(TokenKind.CARET):
            operator = self._advance().value
            node = BinaryOpNode(node, operator, self._parse_power())
        return node

    def _parse_unary(self) -> ExpressionNode:
        if self._at(TokenKind.PLUS, TokenKind.MINUS):
            operator = self._advance().value
            return UnaryOpNode(operator=operator, operand=self._parse_unary())
        return self._parse_primary()

    def _parse_primary(self) -> ExpressionNode:
        current = self._current()
        if current.kind == TokenKind.NUMBER:
            self._advance()
            return NumberNode(current.value)
        if current.kind == TokenKind.IDENTIFIER:
            prefix_derivative = self._try_parse_prefix_derivative()
            if prefix_derivative is not None:
                return prefix_derivative

            name = self._advance().value
            node: ExpressionNode
            if self._at(TokenKind.LPAREN):
                self._advance()
                arguments: list[ExpressionNode] = []
                if not self._at(TokenKind.RPAREN):
                    while True:
                        arguments.append(self._parse_expression())
                        if self._at(TokenKind.COMMA):
                            self._advance()
                            continue
                        break
                self._expect(TokenKind.RPAREN)
                node = FunctionCallNode(name=name, arguments=arguments)
            else:
                node = VariableNode(name=name)

            prime_count = 0
            while self._at(TokenKind.PRIME):
                prime_count += 1
                self._advance()
            if prime_count:
                return DerivativeNode(node, None, prime_count, "prime")
            return node
        if current.kind == TokenKind.LPAREN:
            self._advance()
            node = self._parse_expression()
            self._expect(TokenKind.RPAREN)
            prime_count = 0
            while self._at(TokenKind.PRIME):
                prime_count += 1
                self._advance()
            if prime_count:
                return DerivativeNode(node, None, prime_count, "prime")
            return node
        raise ParserError(f"Unexpected token '{current.value}' at {current.line}:{current.column}.")

    def _try_parse_prefix_derivative(self) -> DerivativeNode | None:
        lhs = self._current()
        if lhs.kind != TokenKind.IDENTIFIER:
            return None
        if self._peek().kind != TokenKind.SLASH or self._peek(2).kind != TokenKind.IDENTIFIER:
            return None

        parsed = _parse_derivative_pair(lhs.value, self._peek(2).value)
        if parsed is None:
            return None
        dependent_name, variable_name, order = parsed
        self._advance()
        self._advance()
        self._advance()
        return DerivativeNode(
            dependent=VariableNode(dependent_name),
            variable=variable_name,
            order=order,
            source_notation="prefix",
        )

    def _starts_implicit_term(self) -> bool:
        return self._at(TokenKind.NUMBER, TokenKind.IDENTIFIER, TokenKind.LPAREN)

    def _matches_word(self, value: str) -> bool:
        return self._current().value == value

    def _matches_phrase(self, *values: str) -> bool:
        for offset, value in enumerate(values):
            if self._peek(offset).value != value:
                return False
        return True

    def _consume_optional_word(self, value: str) -> None:
        if self._matches_word(value):
            self._advance()

    def _consume_newlines(self) -> None:
        while self._at(TokenKind.NEWLINE):
            self._advance()

    def _expect(self, kind: TokenKind) -> Token:
        if not self._at(kind):
            token = self._current()
            raise ParserError(f"Expected {kind.name} at {token.line}:{token.column}, got '{token.value}'.")
        return self._advance()

    def _at(self, *kinds: TokenKind) -> bool:
        return self._current().kind in kinds

    def _current(self) -> Token:
        return self._tokens[self._index]

    def _peek(self, offset: int = 1) -> Token:
        index = min(self._index + offset, len(self._tokens) - 1)
        return self._tokens[index]

    def _advance(self) -> Token:
        token = self._tokens[self._index]
        self._index = min(self._index + 1, len(self._tokens) - 1)
        return token


def _parse_derivative_pair(lhs: str, rhs: str) -> tuple[str, str, int] | None:
    if not lhs.startswith("d") or not rhs.startswith("d"):
        return None
    lhs_rest = lhs[1:]
    rhs_rest = rhs[1:]

    lhs_digits = ""
    while lhs_rest and lhs_rest[0].isdigit():
        lhs_digits += lhs_rest[0]
        lhs_rest = lhs_rest[1:]
    if not lhs_rest:
        return None

    rhs_tail_index = len(rhs_rest)
    while rhs_tail_index > 0 and rhs_rest[rhs_tail_index - 1].isdigit():
        rhs_tail_index -= 1
    variable = rhs_rest[:rhs_tail_index]
    rhs_digits = rhs_rest[rhs_tail_index:]
    if not variable:
        return None

    order = int(lhs_digits or rhs_digits or "1")
    if lhs_digits and rhs_digits and lhs_digits != rhs_digits:
        return None
    return lhs_rest, variable, order


def format_expression(node: ExpressionNode) -> str:
    if isinstance(node, NumberNode):
        return node.text
    if isinstance(node, VariableNode):
        return node.name
    if isinstance(node, UnaryOpNode):
        return f"({node.operator}{format_expression(node.operand)})"
    if isinstance(node, BinaryOpNode):
        return f"({format_expression(node.left)} {node.operator} {format_expression(node.right)})"
    if isinstance(node, FunctionCallNode):
        args = ", ".join(format_expression(arg) for arg in node.arguments)
        return f"{node.name}({args})"
    if isinstance(node, DerivativeNode):
        dependent = format_expression(node.dependent)
        if node.source_notation == "prime":
            return dependent + ("'" * node.order)
        return f"d{node.order if node.order > 1 else ''}{dependent}/d{node.variable}{node.order if node.order > 1 else ''}"
    return repr(node)


def format_program(program: ProgramNode) -> str:
    lines = ["Program"]
    if program.variables.items:
        lines.append("  VariablesNode")
        for item in program.variables.items:
            lines.append(f"    - {item.name}: {item.type_name}")
    if program.constants.items:
        lines.append("  ConstantsNode")
        for item in program.constants.items:
            lines.append(f"    - {item.name} = {format_expression(item.expression)}")
    if program.functions.items:
        lines.append("  FunctionsNode")
        for item in program.functions.items:
            params = ", ".join(item.parameters)
            lines.append(f"    - {item.name}({params}) = {format_expression(item.expression)}")
    if program.equations.items:
        lines.append("  EquationsNode")
        for item in program.equations.items:
            lines.append(f"    - {format_expression(item.left)} = {format_expression(item.right)}")
    if program.domains:
        lines.append("  DomainsNode")
        for item in program.domains:
            lines.append(f"    - {item.variable} in [{format_expression(item.start)}, {format_expression(item.end)}]")
    if program.assumptions.items:
        lines.append("  AssumptionsNode")
        for item in program.assumptions.items:
            value = format_expression(item.value) if isinstance(item.value, ExpressionNode) else item.value
            lines.append(f"    - {item.name} {item.operator} {value}")
    if program.commands.items:
        lines.append("  CommandsNode")
        for item in program.commands.items:
            parts = [item.name]
            if item.target_type != "expression":
                parts.append(f"[{item.target_type}]")
            if item.order:
                parts.append(f"order={item.order}")
            if item.target is not None:
                parts.append(format_expression(item.target))
            lines.append(f"    - {' '.join(parts)}")
    return "\n".join(lines)


@dataclass(slots=True)
class UserFunction:
    name: str
    parameters: tuple[str, ...]
    parameter_symbols: tuple[sp.Symbol, ...]
    expression: sp.Expr


@dataclass(slots=True)
class PlotTrace:
    label: str
    x: np.ndarray
    y: np.ndarray
    color_index: int
    style: str = "line"


@dataclass(slots=True)
class VectorField:
    x: np.ndarray
    y: np.ndarray
    u: np.ndarray
    v: np.ndarray


@dataclass(slots=True)
class SurfacePlot:
    label: str
    x: np.ndarray
    y: np.ndarray
    z: np.ndarray
    x_label: str
    y_label: str
    z_label: str
    color_index: int
    color_values: np.ndarray | None = None
    color_label: str = ""


@dataclass(slots=True)
class SpatialTrace:
    label: str
    x: np.ndarray
    y: np.ndarray
    z: np.ndarray
    x_label: str
    y_label: str
    z_label: str
    color_index: int
    style: str = "line"


@dataclass(slots=True)
class SpatialVectorField:
    label: str
    x: np.ndarray
    y: np.ndarray
    z: np.ndarray
    u: np.ndarray
    v: np.ndarray
    w: np.ndarray
    x_label: str
    y_label: str
    z_label: str
    color_index: int


@dataclass(slots=True)
class PlotPane:
    title: str = ""
    x_label: str = ""
    y_label: str = ""
    z_label: str = ""
    traces: list[PlotTrace] = field(default_factory=list)
    surfaces: list[SurfacePlot] = field(default_factory=list)
    spatial_traces: list[SpatialTrace] = field(default_factory=list)
    spatial_vector_fields: list[SpatialVectorField] = field(default_factory=list)
    vector_field: VectorField | None = None

    @property
    def is_3d(self) -> bool:
        return bool(self.surfaces or self.spatial_traces or self.spatial_vector_fields)


@dataclass(slots=True)
class PlaybackData:
    frame_axis: np.ndarray
    main_x: np.ndarray
    main_y: np.ndarray
    secondary_x: np.ndarray | None = None
    secondary_y: np.ndarray | None = None


@dataclass(slots=True)
class ScriptExecutionResult:
    source: str
    tokens: list[Token]
    ast_text: str
    problem_type: str
    summary_lines: list[str]
    textual_output: str
    main_plot: PlotPane
    secondary_plot: PlotPane
    playback: PlaybackData | None = None
    solutions: list[dict[str, sp.Expr]] = field(default_factory=list)

    @property
    def token_text(self) -> str:
        return "\n".join(token.describe() for token in self.tokens if token.kind != TokenKind.EOF)


@dataclass
class ScriptContext:
    declared_types: dict[str, str] = field(default_factory=dict)
    assumptions: dict[str, list[AssumptionRecord]] = field(default_factory=dict)
    user_constants: dict[str, sp.Expr] = field(default_factory=dict)
    functions: dict[str, UserFunction] = field(default_factory=dict)
    variables: dict[str, sp.Symbol] = field(default_factory=dict)
    equations: list[sp.Eq] = field(default_factory=list)
    domains: dict[str, tuple[float, float]] = field(default_factory=dict)
    commands: list[CommandNode] = field(default_factory=list)
    derivative_variables: list[str] = field(default_factory=list)
    dependent_names: set[str] = field(default_factory=set)
    dependency_graph: dict[str, set[str]] = field(default_factory=dict)
    settings: NumericalControls = field(default_factory=NumericalControls)
    _auto_symbols: dict[str, sp.Symbol] = field(default_factory=dict)
    _dependent_functions: dict[str, Any] = field(default_factory=dict)

    def symbol_for(self, name: str) -> sp.Symbol:
        if name in self.variables:
            return self.variables[name]
        if name in self._auto_symbols:
            return self._auto_symbols[name]

        assumptions = AssumptionsEngine().build_symbol_assumptions(
            self.declared_types.get(name),
            self.assumptions.get(name, []),
        )
        symbol = sp.Symbol(name, **assumptions)
        self._auto_symbols[name] = symbol
        return symbol

    def independent_names(self) -> list[str]:
        if self.domains:
            return list(self.domains.keys())
        if self.derivative_variables:
            return list(dict.fromkeys(self.derivative_variables))
        return ["x"]

    def independent_symbols(self) -> tuple[sp.Symbol, ...]:
        return tuple(self.symbol_for(name) for name in self.independent_names())

    def primary_independent_name(self) -> str:
        names = self.independent_names()
        if "t" in names:
            return "t"
        return names[0]

    def domain_for(self, name: str, fallback: tuple[float, float] = (-10.0, 10.0)) -> tuple[float, float]:
        return self.domains.get(name, fallback)

    def function_symbol(self, name: str) -> Any:
        if name not in self._dependent_functions:
            self._dependent_functions[name] = sp.Function(name)
        return self._dependent_functions[name]


class Interpreter:
    def interpret(self, program: ProgramNode) -> ScriptContext:
        context = ScriptContext()
        context.dependent_names = self._collect_dependent_names(program)
        context.derivative_variables = self._collect_derivative_variables(program)

        for statement in program.statements:
            if isinstance(statement, VariableDeclarationNode):
                context.declared_types[statement.name] = statement.type_name
            elif isinstance(statement, AssumptionNode):
                context.assumptions.setdefault(statement.name, []).append(
                    self._make_assumption_record(statement, context)
                )

        for statement in program.statements:
            if isinstance(statement, VariableDeclarationNode):
                context.variables[statement.name] = context.symbol_for(statement.name)
            elif isinstance(statement, AssignmentNode):
                if statement.name in NUMERICAL_SETTING_NAMES:
                    self._capture_setting(statement, context)
                    continue
                expression = self._to_sympy(statement.expression, context)
                context.dependency_graph[statement.name] = self._dependency_names(statement.expression)
                if _is_constant_expression(expression):
                    context.user_constants[statement.name] = expression
                else:
                    context.equations.append(sp.Eq(context.symbol_for(statement.name), expression))
            elif isinstance(statement, FunctionDefinitionNode):
                parameter_symbols = tuple(sp.Symbol(name) for name in statement.parameters)
                local_symbols = dict(zip(statement.parameters, parameter_symbols))
                expression = self._to_sympy(statement.expression, context, local_symbols)
                context.dependency_graph[statement.name] = self._dependency_names(statement.expression)
                context.functions[statement.name] = UserFunction(
                    name=statement.name,
                    parameters=tuple(statement.parameters),
                    parameter_symbols=parameter_symbols,
                    expression=expression,
                )
            elif isinstance(statement, DomainNode):
                start = float(sp.N(self._to_sympy(statement.start, context)))
                end = float(sp.N(self._to_sympy(statement.end, context)))
                if start == end:
                    raise InterpreterError(f"Domain for '{statement.variable}' cannot have identical bounds.")
                context.domains[statement.variable] = (start, end)
                context.variables[statement.variable] = context.symbol_for(statement.variable)
            elif isinstance(statement, EquationNode):
                left = self._to_sympy(statement.left, context)
                right = self._to_sympy(statement.right, context)
                context.equations.append(sp.Eq(left, right))
            elif isinstance(statement, CommandNode):
                context.commands.append(statement)

        return context

    def _make_assumption_record(self, statement: AssumptionNode, context: ScriptContext) -> AssumptionRecord:
        if isinstance(statement.value, str):
            return AssumptionRecord(
                name=statement.name,
                operator=statement.operator,
                value=AssumptionsEngine().normalize_membership(statement.value),
            )
        return AssumptionRecord(
            name=statement.name,
            operator=statement.operator,
            value=self._to_sympy(statement.value, context),
        )

    def _capture_setting(self, statement: AssignmentNode, context: ScriptContext) -> None:
        value = self._literal_setting_value(statement.expression, context)
        if statement.name == "dt":
            context.settings.dt = float(value)
        elif statement.name == "method":
            context.settings.method = str(value)
        elif statement.name == "resolution":
            context.settings.resolution = str(value)
        elif statement.name == "debug":
            context.settings.debug = str(value).lower() in {"on", "true", "1", "yes"}
        elif statement.name == "solution":
            context.settings.selected_solution = max(0, int(float(value)) - 1)

    def _literal_setting_value(self, node: ExpressionNode, context: ScriptContext) -> float | str:
        if isinstance(node, NumberNode):
            return float(node.text)
        if isinstance(node, VariableNode):
            return node.name
        value = self._to_sympy(node, context)
        try:
            return float(sp.N(value))
        except Exception as exc:
            raise InterpreterError(f"Unable to interpret setting value '{format_expression(node)}'.") from exc

    def _dependency_names(self, node: ExpressionNode) -> set[str]:
        found: set[str] = set()

        def walk(current: ExpressionNode) -> None:
            if isinstance(current, VariableNode):
                found.add(current.name)
                return
            if isinstance(current, FunctionCallNode):
                found.add(current.name)
                for argument in current.arguments:
                    walk(argument)
                return
            if isinstance(current, DerivativeNode):
                walk(current.dependent)
                if current.variable is not None:
                    found.add(current.variable)
                return
            if isinstance(current, UnaryOpNode):
                walk(current.operand)
                return
            if isinstance(current, BinaryOpNode):
                walk(current.left)
                walk(current.right)

        walk(node)
        return found

    def _collect_dependent_names(self, program: ProgramNode) -> set[str]:
        found: set[str] = set()

        def walk(node: ExpressionNode) -> None:
            if isinstance(node, DerivativeNode):
                if isinstance(node.dependent, VariableNode):
                    found.add(node.dependent.name)
                elif isinstance(node.dependent, FunctionCallNode):
                    found.add(node.dependent.name)
                walk(node.dependent)
                return
            if isinstance(node, BinaryOpNode):
                walk(node.left)
                walk(node.right)
                return
            if isinstance(node, UnaryOpNode):
                walk(node.operand)
                return
            if isinstance(node, FunctionCallNode):
                for argument in node.arguments:
                    walk(argument)

        for statement in program.statements:
            if isinstance(statement, EquationNode):
                walk(statement.left)
                walk(statement.right)
        return found

    def _collect_derivative_variables(self, program: ProgramNode) -> list[str]:
        found: list[str] = []

        def walk(node: ExpressionNode) -> None:
            if isinstance(node, DerivativeNode):
                if node.variable is not None:
                    found.append(node.variable)
                walk(node.dependent)
                return
            if isinstance(node, BinaryOpNode):
                walk(node.left)
                walk(node.right)
                return
            if isinstance(node, UnaryOpNode):
                walk(node.operand)
                return
            if isinstance(node, FunctionCallNode):
                for argument in node.arguments:
                    walk(argument)

        for statement in program.statements:
            if isinstance(statement, EquationNode):
                walk(statement.left)
                walk(statement.right)
        return list(dict.fromkeys(found))

    def _to_sympy(
        self,
        node: ExpressionNode,
        context: ScriptContext,
        local_symbols: dict[str, sp.Expr] | None = None,
    ) -> sp.Expr:
        local_symbols = local_symbols or {}
        if isinstance(node, NumberNode):
            if any(ch in node.text for ch in ".eE"):
                return sp.Float(node.text)
            return sp.Integer(node.text)
        if isinstance(node, VariableNode):
            if node.name in local_symbols:
                return local_symbols[node.name]
            if node.name in context.user_constants:
                return context.user_constants[node.name]
            if node.name in GLOBAL_CONSTANTS:
                return GLOBAL_CONSTANTS[node.name]
            if node.name in context.dependent_names and node.name not in context.independent_names():
                return context.function_symbol(node.name)(*context.independent_symbols())
            return context.symbol_for(node.name)
        if isinstance(node, UnaryOpNode):
            operand = self._to_sympy(node.operand, context, local_symbols)
            return +operand if node.operator == "+" else -operand
        if isinstance(node, BinaryOpNode):
            left = self._to_sympy(node.left, context, local_symbols)
            right = self._to_sympy(node.right, context, local_symbols)
            if node.operator == "+":
                return left + right
            if node.operator == "-":
                return left - right
            if node.operator == "*":
                return left * right
            if node.operator == "/":
                return left / right
            if node.operator == "^":
                return left ** right
            raise InterpreterError(f"Unsupported operator '{node.operator}'.")
        if isinstance(node, FunctionCallNode):
            arguments = [self._to_sympy(arg, context, local_symbols) for arg in node.arguments]
            if node.name in context.functions:
                function = context.functions[node.name]
                if len(arguments) != len(function.parameters):
                    raise InterpreterError(f"Function '{node.name}' expects {len(function.parameters)} arguments.")
                substitutions = {
                    param_sym: arg
                    for param_sym, arg in zip(function.parameter_symbols, arguments)
                }
                return function.expression.subs(substitutions)
            if node.name in GLOBAL_FUNCTIONS:
                return GLOBAL_FUNCTIONS[node.name](*arguments)
            implementation = function_registry.resolve_function(node.name)
            if implementation is not None:
                return implementation(*arguments)
            return context.function_symbol(node.name)(*arguments)
        if isinstance(node, DerivativeNode):
            variable_name = node.variable or context.primary_independent_name()
            variable_symbol = context.symbol_for(variable_name)
            if isinstance(node.dependent, VariableNode):
                if len(context.independent_symbols()) > 1:
                    dependent_expr = context.function_symbol(node.dependent.name)(*context.independent_symbols())
                else:
                    dependent_expr = context.function_symbol(node.dependent.name)(variable_symbol)
            else:
                dependent_expr = self._to_sympy(node.dependent, context, local_symbols)
            return sp.Derivative(dependent_expr, (variable_symbol, node.order))
        raise InterpreterError(f"Unsupported AST node: {type(node).__name__}")


def _is_constant_expression(expression: sp.Expr) -> bool:
    if expression.free_symbols:
        return False
    if expression.atoms(sp.Derivative):
        return False
    return not any(isinstance(atom, AppliedUndef) for atom in expression.atoms(AppliedUndef))


@dataclass(slots=True)
class OdeBundle:
    time: np.ndarray
    state_names: list[str]
    states: dict[str, np.ndarray]
    phase_x: np.ndarray | None
    phase_y: np.ndarray | None
    phase_labels: tuple[str, str] | None
    vector_field: VectorField | None
    symbolic: str | None
    events: list[EventSummary]
    method: str
    function_terms: list[sp.Expr]
    time_symbol: sp.Symbol


class Solver:
    def __init__(self) -> None:
        self._analysis_engine = AnalysisEngine()
        self._assumptions_engine = AssumptionsEngine()
        self._event_engine = EventEngine()
        self._interpreter = Interpreter()
        self._optimization_engine = OptimizationEngine()
        self._transformation_engine = TransformationEngine()

    def solve(
        self,
        source: str,
        tokens: list[Token],
        ast_text: str,
        context: ScriptContext,
    ) -> ScriptExecutionResult:
        problem_type = self._classify(context)
        if problem_type == "function_plot":
            return self._solve_function_plot(source, tokens, ast_text, context)
        if problem_type == "algebraic":
            return self._solve_algebraic(source, tokens, ast_text, context)
        if problem_type == "ode":
            return self._solve_ode(source, tokens, ast_text, context)
        if problem_type == "pde":
            raise SolverError(
                "PDE parsing is available, but numerical PDE evolution in this lab currently "
                "requires future extension beyond the present plugin."
            )
        raise SolverError("Unable to classify the submitted script.")

    def _classify(self, context: ScriptContext) -> str:
        if not context.equations:
            return "function_plot"

        derivative_atoms = [
            derivative
            for equation in context.equations
            for derivative in equation.atoms(sp.Derivative)
        ]
        if derivative_atoms:
            derivative_variables: set[str] = set()
            for derivative in derivative_atoms:
                derivative_variables.update(symbol.name for symbol in derivative.variables)
            return "pde" if len(derivative_variables) > 1 else "ode"

        plot_commands = [command for command in context.commands if command.name == "plot"]
        if plot_commands and not any(command.name == "solve" for command in context.commands):
            return "function_plot"
        report = self._analysis_engine.classify_equations(context.equations)
        if report.classification == "pde":
            return "pde"
        if any(equation.atoms(sp.Derivative) for equation in context.equations):
            return "ode"
        return "algebraic"

    def _solve_function_plot(
        self,
        source: str,
        tokens: list[Token],
        ast_text: str,
        context: ScriptContext,
    ) -> ScriptExecutionResult:
        plot_commands = [command for command in context.commands if command.name == "plot"]
        summary_lines = ["Problem type: Function plot", *self._analysis_lines_for_context(context)]
        summary_lines.extend(self._transformation_lines(context))
        if not plot_commands:
            summary_lines.append("No explicit plot requested.")
        main_plot, secondary_plot = self._build_expression_plot_panes(context, plot_commands)
        textual_output = self._compose_textual_output(
            "Plot execution",
            summary_lines,
            context,
            extra_sections=self._debug_sections(context, "function_plot"),
        )

        return ScriptExecutionResult(
            source=source,
            tokens=tokens,
            ast_text=ast_text,
            problem_type="function_plot",
            summary_lines=summary_lines,
            textual_output=textual_output,
            main_plot=main_plot,
            secondary_plot=secondary_plot,
            playback=None,
        )

    def _solve_algebraic(
        self,
        source: str,
        tokens: list[Token],
        ast_text: str,
        context: ScriptContext,
    ) -> ScriptExecutionResult:
        equations = context.equations
        free_symbols = sorted(
            {symbol for equation in equations for symbol in equation.free_symbols},
            key=lambda symbol: symbol.name,
        )
        unknowns = [symbol for symbol in free_symbols if symbol.name not in context.user_constants]
        if not unknowns:
            raise SolverError("No unknown variables were found in the algebraic system.")

        solutions = sp.solve(equations, unknowns, dict=True)
        selected_index = min(context.settings.selected_solution, max(len(solutions) - 1, 0))
        solution_lines = [f"Solution {index + 1}: {solution}" for index, solution in enumerate(solutions)] or [
            "No closed-form solution was returned by SymPy."
        ]
        summary_lines = [
            "Problem type: Algebraic solve",
            f"Unknowns: {', '.join(symbol.name for symbol in unknowns)}",
            f"Stored solutions: {len(solutions)}",
        ]
        if solutions:
            summary_lines.append(f"Selected solution index: {selected_index + 1}")
        summary_lines.extend(self._analysis_lines_for_context(context))
        summary_lines.extend(self._transformation_lines(context))

        textual_output = self._compose_textual_output(
            "Algebraic solve",
            summary_lines + solution_lines,
            context,
            extra_sections=self._debug_sections(context, "algebraic"),
        )
        plot_commands = [command for command in context.commands if command.name == "plot"]
        main_plot, secondary_plot = self._build_expression_plot_panes(context, plot_commands)

        return ScriptExecutionResult(
            source=source,
            tokens=tokens,
            ast_text=ast_text,
            problem_type="algebraic",
            summary_lines=summary_lines,
            textual_output=textual_output,
            main_plot=main_plot,
            secondary_plot=secondary_plot,
            playback=None,
            solutions=solutions,
        )

    def _solve_ode(
        self,
        source: str,
        tokens: list[Token],
        ast_text: str,
        context: ScriptContext,
    ) -> ScriptExecutionResult:
        derivative_atoms = sorted(
            {derivative for equation in context.equations for derivative in equation.atoms(sp.Derivative)},
            key=str,
        )
        if not derivative_atoms:
            raise SolverError("No derivatives were found in the submitted ODE.")

        time_symbol = derivative_atoms[0].variables[0]
        t0, t1 = context.domain_for(time_symbol.name, (0.0, 10.0))
        if t1 < t0:
            t0, t1 = t1, t0
        t_eval = self._optimization_engine.time_samples(t0, t1, context.settings)

        function_terms = sorted(
            {derivative.expr for derivative in derivative_atoms if derivative.expr.is_Function},
            key=str,
        )
        highest_order = max(sum(order for _, order in derivative.variable_count) for derivative in derivative_atoms)
        if len(function_terms) == 1 and highest_order == 2:
            bundle = self._solve_second_order_scalar(context, context.equations, function_terms[0], time_symbol, t_eval)
        else:
            bundle = self._solve_first_order_system(context, context.equations, function_terms, time_symbol, t_eval)

        summary_lines = [
            "Problem type: ODE",
            f"States: {', '.join(bundle.state_names)}",
            f"Time window: [{bundle.time[0]:.2f}, {bundle.time[-1]:.2f}]",
            f"Numerical integrator: {bundle.method}",
        ]
        if bundle.symbolic:
            summary_lines.append("Symbolic solution available.")
        for event_summary in bundle.events:
            if event_summary.times:
                summary_lines.append(
                    f"Event '{event_summary.label}' at t = "
                    + ", ".join(f"{value:.3f}" for value in event_summary.times)
                )
        summary_lines.extend(self._analysis_lines_for_context(context))
        summary_lines.extend(self._transformation_lines(context))

        plot_commands = [command for command in context.commands if command.name == "plot"]
        if not plot_commands:
            summary_lines.append("No explicit plot requested.")
        main_plot, secondary_plot, playback = self._build_ode_plot_panes(bundle, plot_commands, context)

        textual_lines = ["ODE solve", "", *summary_lines]
        if bundle.symbolic:
            textual_lines.extend(["", bundle.symbolic])
        debug_sections = self._debug_sections(context, "ode")
        if debug_sections:
            textual_lines.extend(["", *debug_sections])

        return ScriptExecutionResult(
            source=source,
            tokens=tokens,
            ast_text=ast_text,
            problem_type="ode",
            summary_lines=summary_lines,
            textual_output="\n".join(textual_lines),
            main_plot=main_plot,
            secondary_plot=secondary_plot,
            playback=playback,
        )

    def _solve_second_order_scalar(
        self,
        context: ScriptContext,
        equations: list[sp.Eq],
        function_term: sp.Expr,
        time_symbol: sp.Symbol,
        t_eval: np.ndarray,
    ) -> OdeBundle:
        acceleration_term = sp.Derivative(function_term, (time_symbol, 2))
        rhs_candidates = sp.solve(equations[0], acceleration_term)
        if not rhs_candidates:
            raise SolverError("Unable to isolate the second derivative for numerical integration.")
        rhs_expression = rhs_candidates[0]

        position_symbol = sp.Symbol(function_term.func.__name__)
        velocity_symbol = sp.Symbol(f"d{function_term.func.__name__}")
        rhs_expression = rhs_expression.subs(
            {
                function_term: position_symbol,
                sp.Derivative(function_term, time_symbol): velocity_symbol,
            }
        )

        x0 = self._resolve_initial_condition(context, function_term.func.__name__, 1.0)
        v0 = self._resolve_initial_condition(context, "v", 0.0)
        rhs_function = sp.lambdify((time_symbol, position_symbol, velocity_symbol), rhs_expression, modules=["numpy"])

        def system_rhs(t: float, state: np.ndarray) -> np.ndarray:
            return np.asarray([state[1], rhs_function(t, state[0], state[1])], dtype=np.float64)

        events, labels = self._build_second_order_events(
            context,
            time_symbol,
            function_term,
            position_symbol,
            velocity_symbol,
        )
        method = self._optimization_engine.choose_method("ode", context.settings, system_size=2)
        solution = solve_ivp(
            system_rhs,
            (float(t_eval[0]), float(t_eval[-1])),
            y0=np.asarray([x0, v0], dtype=np.float64),
            t_eval=t_eval,
            method=method,
            events=events or None,
            rtol=1e-7,
            atol=1e-9,
        )
        if not solution.success:
            raise SolverError(solution.message)

        position = solution.y[0]
        velocity = solution.y[1]
        vector_field = self._build_vector_field(
            position,
            velocity,
            lambda x_mesh, y_mesh: (y_mesh, rhs_function(float(t_eval[0]), x_mesh, y_mesh)),
        )
        dsolve_text = self._attempt_dsolve(
            equations[0],
            initial_conditions={
                function_term.subs(time_symbol, float(t_eval[0])): x0,
                sp.diff(function_term, time_symbol).subs(time_symbol, float(t_eval[0])): v0,
            },
        )

        return OdeBundle(
            time=solution.t,
            state_names=[function_term.func.__name__, f"d{function_term.func.__name__}/dt"],
            states={
                function_term.func.__name__: position,
                f"d{function_term.func.__name__}/dt": velocity,
            },
            phase_x=position,
            phase_y=velocity,
            phase_labels=(function_term.func.__name__, f"d{function_term.func.__name__}/dt"),
            vector_field=vector_field,
            symbolic=dsolve_text,
            events=self._event_engine.summarize(labels, list(solution.t_events) if solution.t_events else []),
            method=method,
            function_terms=[function_term],
            time_symbol=time_symbol,
        )

    def _solve_first_order_system(
        self,
        context: ScriptContext,
        equations: list[sp.Eq],
        function_terms: list[sp.Expr],
        time_symbol: sp.Symbol,
        t_eval: np.ndarray,
    ) -> OdeBundle:
        derivative_terms = [sp.Derivative(function_term, time_symbol) for function_term in function_terms]
        solved = sp.solve(equations, derivative_terms, dict=True)
        if not solved:
            raise SolverError("Unable to isolate the first derivatives for the ODE system.")
        rhs_map = solved[0]

        state_symbols = [sp.Symbol(function_term.func.__name__) for function_term in function_terms]
        substitutions = {
            function_term: state_symbol
            for function_term, state_symbol in zip(function_terms, state_symbols)
        }
        rhs_expressions = [
            sp.simplify(rhs_map[derivative].subs(substitutions))
            for derivative in derivative_terms
        ]
        rhs_function = sp.lambdify((time_symbol, *state_symbols), rhs_expressions, modules=["numpy"])
        initial_state = np.asarray(
            [
                self._resolve_initial_condition(
                    context,
                    function_term.func.__name__,
                    default=1.0 if index == 0 else 0.0,
                )
                for index, function_term in enumerate(function_terms)
            ],
            dtype=np.float64,
        )

        def system_rhs(t: float, state: np.ndarray) -> np.ndarray:
            values = rhs_function(t, *state)
            return np.asarray(values, dtype=np.float64)

        events, labels = self._build_first_order_events(context, time_symbol, function_terms, state_symbols)
        method = self._optimization_engine.choose_method("ode", context.settings, system_size=len(function_terms))
        solution = solve_ivp(
            system_rhs,
            (float(t_eval[0]), float(t_eval[-1])),
            y0=initial_state,
            t_eval=t_eval,
            method=method,
            events=events or None,
            rtol=1e-7,
            atol=1e-9,
        )
        if not solution.success:
            raise SolverError(solution.message)

        vector_field = None
        if len(function_terms) == 2:
            def field_builder(x_mesh: np.ndarray, y_mesh: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
                values = rhs_function(float(t_eval[0]), x_mesh, y_mesh)
                return np.asarray(values[0], dtype=np.float64), np.asarray(values[1], dtype=np.float64)

            vector_field = self._build_vector_field(solution.y[0], solution.y[1], field_builder)

        dsolve_text = None
        if len(function_terms) == 1:
            dsolve_text = self._attempt_dsolve(
                equations[0],
                initial_conditions={function_terms[0].subs(time_symbol, float(t_eval[0])): float(initial_state[0])},
            )

        return OdeBundle(
            time=solution.t,
            state_names=[function_term.func.__name__ for function_term in function_terms],
            states={
                function_term.func.__name__: solution.y[index]
                for index, function_term in enumerate(function_terms)
            },
            phase_x=solution.y[0] if len(function_terms) >= 2 else None,
            phase_y=solution.y[1] if len(function_terms) >= 2 else None,
            phase_labels=(
                function_terms[0].func.__name__,
                function_terms[1].func.__name__,
            ) if len(function_terms) >= 2 else None,
            vector_field=vector_field,
            symbolic=dsolve_text,
            events=self._event_engine.summarize(labels, list(solution.t_events) if solution.t_events else []),
            method=method,
            function_terms=function_terms,
            time_symbol=time_symbol,
        )

    def _build_expression_plot_panes(
        self,
        context: ScriptContext,
        plot_commands: list[CommandNode],
    ) -> tuple[PlotPane, PlotPane]:
        main_traces: list[PlotTrace] = []
        main_surfaces: list[SurfacePlot] = []
        main_spatial_traces: list[SpatialTrace] = []
        main_spatial_vector_fields: list[SpatialVectorField] = []
        secondary_traces: list[PlotTrace] = []
        secondary_spatial_traces: list[SpatialTrace] = []
        secondary_spatial_vector_fields: list[SpatialVectorField] = []
        for index, command in enumerate(plot_commands):
            if command.target_type in {
                "expression",
                "derivative",
                "integral",
                "real_part",
                "imaginary_part",
                "magnitude",
                "phase",
            } and command.target is not None:
                traces, surface = self._expression_plot_data(command, context, index)
                if traces:
                    if main_surfaces or main_spatial_traces or main_spatial_vector_fields:
                        secondary_traces.extend(traces)
                    else:
                        main_traces.extend(traces)
                elif surface is not None:
                    if main_traces:
                        secondary_traces.extend(main_traces)
                        main_traces.clear()
                    main_surfaces.append(surface)
            elif command.target_type == "surface":
                if main_traces:
                    secondary_traces.extend(main_traces)
                    main_traces.clear()
                main_surfaces.append(self._parametric_surface_plot(context, command, index))
            elif command.target_type == "parametric":
                parametric_trace = self._parametric_trace(context, index)
                if isinstance(parametric_trace, SpatialTrace):
                    if main_traces:
                        secondary_traces.extend(main_traces)
                        main_traces.clear()
                    if main_surfaces or main_spatial_traces or main_spatial_vector_fields:
                        main_spatial_traces.append(parametric_trace)
                    else:
                        secondary_spatial_traces.append(parametric_trace)
                else:
                    secondary_traces.append(parametric_trace)
            elif command.target_type == "implicit":
                implicit_trace = self._implicit_trace(context, index)
                if isinstance(implicit_trace, SpatialTrace):
                    if main_traces:
                        secondary_traces.extend(main_traces)
                        main_traces.clear()
                    if main_surfaces or main_spatial_traces or main_spatial_vector_fields:
                        main_spatial_traces.append(implicit_trace)
                    else:
                        secondary_spatial_traces.append(implicit_trace)
                else:
                    secondary_traces.append(implicit_trace)
            elif command.target_type == "vector_field":
                spatial_vector_field = self._function_plot_vector_field(context, index)
                if spatial_vector_field is not None:
                    if main_traces:
                        secondary_traces.extend(main_traces)
                        main_traces.clear()
                    if main_surfaces or main_spatial_traces or main_spatial_vector_fields:
                        main_spatial_vector_fields.append(spatial_vector_field)
                    else:
                        secondary_spatial_vector_fields.append(spatial_vector_field)

        if main_surfaces or main_spatial_traces or main_spatial_vector_fields:
            first_spatial = main_surfaces[0] if main_surfaces else (
                main_spatial_traces[0] if main_spatial_traces else main_spatial_vector_fields[0]
            )
            main_pane = PlotPane(
                title="3D scene",
                x_label=first_spatial.x_label,
                y_label=first_spatial.y_label,
                z_label=first_spatial.z_label,
                surfaces=main_surfaces,
                spatial_traces=main_spatial_traces,
                spatial_vector_fields=main_spatial_vector_fields,
            )
        else:
            main_pane = PlotPane(
                title="Scalar plot" if main_traces else "No explicit scalar plot requested",
                x_label=context.primary_independent_name() if main_traces else "",
                y_label="Value" if main_traces else "",
                traces=main_traces,
            )

        if secondary_spatial_traces or secondary_spatial_vector_fields:
            first_spatial = secondary_spatial_traces[0] if secondary_spatial_traces else secondary_spatial_vector_fields[0]
            secondary_pane = PlotPane(
                title="3D geometric plot",
                x_label=first_spatial.x_label,
                y_label=first_spatial.y_label,
                z_label=first_spatial.z_label,
                traces=secondary_traces,
                spatial_traces=secondary_spatial_traces,
                spatial_vector_fields=secondary_spatial_vector_fields,
                vector_field=None,
            )
        else:
            secondary_pane = PlotPane(
                title="Geometric plot" if secondary_traces else "No explicit geometric plot requested",
                x_label="x" if secondary_traces else "",
                y_label="y" if secondary_traces else "",
                traces=secondary_traces,
                vector_field=None,
            )

        return main_pane, secondary_pane

    def _expression_plot_data(
        self,
        command: CommandNode,
        context: ScriptContext,
        color_index: int,
    ) -> tuple[list[PlotTrace], SurfacePlot | None]:
        expression, variable_names = self._resolve_plot_target(command.target, context, self._interpreter)
        label = format_expression(command.target)

        if len(variable_names) == 2:
            if command.target_type != "expression":
                raise SolverError("Only direct expression plots support two-variable 3D surfaces.")
            return [], self._surface_from_expression(
                expression,
                variable_names[0],
                variable_names[1],
                label,
                context,
                color_index,
            )
        if len(variable_names) != 1:
            raise SolverError("Plots currently support expressions with one or two independent variables.")

        variable_name = variable_names[0]
        variable_symbol = context.symbol_for(variable_name)
        x0, x1 = context.domain_for(variable_name)
        x_values = np.linspace(x0, x1, 800, dtype=np.float64)
        traces: list[PlotTrace] = []

        if command.target_type == "derivative":
            expression = sp.diff(expression, variable_symbol, command.order or 1)
            label = f"d^{command.order or 1}/d{variable_name}^{command.order or 1} {label}"
        elif command.target_type == "integral":
            integral_expression = sp.integrate(expression, variable_symbol)
            if integral_expression.has(sp.Integral):
                sampled = self._sample_expression(expression, variable_symbol, x_values)
                traces.append(
                    PlotTrace(
                        f"Integral {label}",
                        x_values,
                        cumulative_trapezoid(np.real(sampled), x_values, initial=0.0),
                        color_index,
                    )
                )
                return traces, None
            expression = integral_expression
            label = f"Integral {label}"
        elif command.target_type == "real_part":
            expression = sp.re(expression)
            label = f"Re({label})"
        elif command.target_type == "imaginary_part":
            expression = sp.im(expression)
            label = f"Im({label})"
        elif command.target_type == "magnitude":
            expression = sp.Abs(expression)
            label = f"|{label}|"
        elif command.target_type == "phase":
            expression = sp.arg(expression)
            label = f"arg({label})"

        sampled = self._sample_expression(expression, variable_symbol, x_values)
        if command.target_type == "expression" and np.iscomplexobj(sampled) and np.max(np.abs(np.imag(sampled))) > 1e-10:
            traces.append(PlotTrace(f"{label} real", x_values, np.real(sampled), color_index))
            traces.append(PlotTrace(f"{label} imag", x_values, np.imag(sampled), color_index + 1))
            return traces, None
        traces.append(PlotTrace(label, x_values, np.real(sampled).astype(np.float64), color_index))
        return traces, None

    def _parametric_surface_plot(
        self,
        context: ScriptContext,
        command: CommandNode,
        color_index: int,
    ) -> SurfacePlot:
        mapping = self._equation_symbol_mapping(context)
        if not {"x", "y", "z"}.issubset(mapping):
            raise SolverError("Surface plotting requires expressions for x, y, and z over two parameters.")

        parameter_names = self._surface_parameter_names((mapping["x"], mapping["y"], mapping["z"]), context)
        mesh_u, mesh_v = self._surface_parameter_grid(context, parameter_names, self._surface_sample_count(context.settings))
        x_values = self._sample_surface_expression(mapping["x"], parameter_names, mesh_u, mesh_v, context, "Surface x-coordinate")
        y_values = self._sample_surface_expression(mapping["y"], parameter_names, mesh_u, mesh_v, context, "Surface y-coordinate")
        z_values = self._sample_surface_expression(mapping["z"], parameter_names, mesh_u, mesh_v, context, "Surface z-coordinate")

        color_values = None
        color_label = ""
        color_target = command.target or self._default_surface_color_target(mapping)
        if color_target is not None:
            color_expression, _ = self._resolve_plot_target(color_target, context, self._interpreter)
            color_values = self._sample_surface_expression(
                color_expression,
                parameter_names,
                mesh_u,
                mesh_v,
                context,
                "Surface colour field",
            )
            color_label = format_expression(color_target)

        return SurfacePlot(
            label="parametric surface",
            x=x_values,
            y=y_values,
            z=z_values,
            x_label="x",
            y_label="y",
            z_label="z",
            color_index=color_index,
            color_values=color_values,
            color_label=color_label,
        )

    def _function_plot_vector_field(
        self,
        context: ScriptContext,
        color_index: int,
    ) -> SpatialVectorField | None:
        mapping = self._equation_symbol_mapping(context)
        if not {"x", "y", "z"}.issubset(mapping):
            return None

        component_names = self._vector_component_names(mapping)
        if component_names is None:
            return None

        parameter_names = self._surface_parameter_names((mapping["x"], mapping["y"], mapping["z"]), context)
        mesh_u, mesh_v = self._surface_parameter_grid(context, parameter_names, self._vector_sample_count(context.settings))

        x_values = self._sample_surface_expression(mapping["x"], parameter_names, mesh_u, mesh_v, context, "Vector field x positions")
        y_values = self._sample_surface_expression(mapping["y"], parameter_names, mesh_u, mesh_v, context, "Vector field y positions")
        z_values = self._sample_surface_expression(mapping["z"], parameter_names, mesh_u, mesh_v, context, "Vector field z positions")
        u_values = self._sample_surface_expression(mapping[component_names[0]], parameter_names, mesh_u, mesh_v, context, "Vector field u component")
        v_values = self._sample_surface_expression(mapping[component_names[1]], parameter_names, mesh_u, mesh_v, context, "Vector field v component")
        w_values = self._sample_surface_expression(mapping[component_names[2]], parameter_names, mesh_u, mesh_v, context, "Vector field w component")

        return SpatialVectorField(
            label="vector field",
            x=x_values,
            y=y_values,
            z=z_values,
            u=u_values,
            v=v_values,
            w=w_values,
            x_label="x",
            y_label="y",
            z_label="z",
            color_index=color_index,
        )

    def _surface_parameter_names(
        self,
        expressions: Sequence[sp.Expr],
        context: ScriptContext,
    ) -> tuple[str, str]:
        names = sorted(
            {
                symbol.name
                for expression in expressions
                for symbol in expression.free_symbols
            }
        )
        if len(names) == 2:
            return names[0], names[1]

        domain_names = [name for name in context.domains if name not in {"x", "y", "z"}]
        if len(domain_names) == 2:
            return domain_names[0], domain_names[1]
        raise SolverError("Surface plotting requires exactly two parameter domains for x, y, and z.")

    def _surface_parameter_grid(
        self,
        context: ScriptContext,
        parameter_names: tuple[str, str],
        sample_count: int,
    ) -> tuple[np.ndarray, np.ndarray]:
        u0, u1 = context.domain_for(parameter_names[0], (0.0, 2.0 * float(np.pi)))
        v0, v1 = context.domain_for(parameter_names[1], (0.0, 2.0 * float(np.pi)))
        u_values = np.linspace(u0, u1, sample_count, dtype=np.float64)
        v_values = np.linspace(v0, v1, sample_count, dtype=np.float64)
        return np.meshgrid(u_values, v_values)

    def _sample_surface_expression(
        self,
        expression: sp.Expr,
        parameter_names: tuple[str, str],
        mesh_u: np.ndarray,
        mesh_v: np.ndarray,
        context: ScriptContext,
        description: str,
    ) -> np.ndarray:
        function = sp.lambdify(
            (context.symbol_for(parameter_names[0]), context.symbol_for(parameter_names[1])),
            expression,
            modules=["numpy"],
        )
        return self._coerce_real_grid(function(mesh_u, mesh_v), mesh_u.shape, description)

    def _default_surface_color_target(self, mapping: dict[str, sp.Expr]) -> ExpressionNode | None:
        for name in ("color", "rho", "rho_ss", "density"):
            if name in mapping:
                return VariableNode(name)
        return None

    def _vector_component_names(self, mapping: dict[str, sp.Expr]) -> tuple[str, str, str] | None:
        for names in (("U", "V", "W"), ("u", "v", "w"), ("Vx", "Vy", "Vz"), ("vx", "vy", "vz")):
            if all(name in mapping for name in names):
                return names
        return None

    def _vector_sample_count(self, controls: NumericalControls) -> int:
        return {
            "low": 10,
            "medium": 14,
            "high": 18,
        }.get(controls.resolution.lower(), 14)

    def _parametric_trace(self, context: ScriptContext, color_index: int) -> PlotTrace | SpatialTrace:
        mapping = self._equation_symbol_mapping(context)
        if "x" not in mapping or "y" not in mapping:
            raise SolverError("Parametric plotting requires expressions for both x and y.")

        x_expression = mapping["x"]
        y_expression = mapping["y"]
        z_expression = mapping.get("z")
        symbols = x_expression.free_symbols | y_expression.free_symbols
        if z_expression is not None:
            symbols |= z_expression.free_symbols
        parameter_name = next(
            (symbol.name for symbol in sorted(symbols, key=lambda symbol: symbol.name) if symbol.name not in {"x", "y", "z"}),
            context.primary_independent_name(),
        )
        t0, t1 = context.domain_for(parameter_name, (0.0, 2.0 * float(np.pi)))
        parameter_symbol = context.symbol_for(parameter_name)
        parameter_values = np.linspace(t0, t1, 900, dtype=np.float64)
        x_values = np.real(self._sample_expression(x_expression, parameter_symbol, parameter_values))
        y_values = np.real(self._sample_expression(y_expression, parameter_symbol, parameter_values))
        if z_expression is None:
            return PlotTrace("parametric path", x_values, y_values, color_index)
        z_values = np.real(self._sample_expression(z_expression, parameter_symbol, parameter_values))
        return SpatialTrace(
            label="parametric path",
            x=x_values,
            y=y_values,
            z=z_values,
            x_label="x",
            y_label="y",
            z_label="z",
            color_index=color_index,
        )

    def _implicit_trace(self, context: ScriptContext, color_index: int) -> PlotTrace | SpatialTrace:
        residual, variable_names = self._infer_implicit_expression(context)
        if len(variable_names) == 2:
            x_name, y_name = variable_names
            x0, x1 = context.domain_for(x_name, (-2.0, 2.0))
            y0, y1 = context.domain_for(y_name, (-2.0, 2.0))
            x_values = np.linspace(x0, x1, 180, dtype=np.float64)
            y_values = np.linspace(y0, y1, 180, dtype=np.float64)
            mesh_x, mesh_y = np.meshgrid(x_values, y_values)
            function = sp.lambdify((context.symbol_for(x_name), context.symbol_for(y_name)), residual, modules=["numpy"])
            z_values = self._coerce_real_grid(function(mesh_x, mesh_y), mesh_x.shape, "Implicit curve residual")
            curve_x, curve_y = self._marching_squares(x_values, y_values, z_values)
            return PlotTrace("implicit curve", curve_x, curve_y, color_index)

        x_name, y_name, z_name = variable_names
        sample_count = self._implicit_sample_count(context.settings)
        x0, x1 = context.domain_for(x_name, (-2.0, 2.0))
        y0, y1 = context.domain_for(y_name, (-2.0, 2.0))
        z0, z1 = context.domain_for(z_name, (-2.0, 2.0))
        x_values = np.linspace(x0, x1, sample_count, dtype=np.float64)
        y_values = np.linspace(y0, y1, sample_count, dtype=np.float64)
        z_values = np.linspace(z0, z1, sample_count, dtype=np.float64)
        mesh_x, mesh_y, mesh_z = np.meshgrid(x_values, y_values, z_values, indexing="ij")
        function = sp.lambdify(
            (context.symbol_for(x_name), context.symbol_for(y_name), context.symbol_for(z_name)),
            residual,
            modules=["numpy"],
        )
        residual_values = self._coerce_real_grid(
            function(mesh_x, mesh_y, mesh_z),
            mesh_x.shape,
            "Implicit surface residual",
        )
        point_x, point_y, point_z = self._implicit_surface_points(x_values, y_values, z_values, residual_values)
        if point_x.size == 0:
            raise SolverError("Implicit surface sampling found no points in the selected 3D domain.")
        return SpatialTrace(
            label="implicit surface",
            x=point_x,
            y=point_y,
            z=point_z,
            x_label=x_name,
            y_label=y_name,
            z_label=z_name,
            color_index=color_index,
            style="points",
        )

    def _surface_from_expression(
        self,
        expression: sp.Expr,
        x_name: str,
        y_name: str,
        label: str,
        context: ScriptContext,
        color_index: int,
    ) -> SurfacePlot:
        sample_count = self._surface_sample_count(context.settings)
        x0, x1 = context.domain_for(x_name)
        y0, y1 = context.domain_for(y_name)
        x_values = np.linspace(x0, x1, sample_count, dtype=np.float64)
        y_values = np.linspace(y0, y1, sample_count, dtype=np.float64)
        mesh_x, mesh_y = np.meshgrid(x_values, y_values)
        function = sp.lambdify((context.symbol_for(x_name), context.symbol_for(y_name)), expression, modules=["numpy"])
        z_values = self._coerce_real_grid(function(mesh_x, mesh_y), mesh_x.shape, f"Surface '{label}'")
        return SurfacePlot(
            label=label,
            x=mesh_x,
            y=mesh_y,
            z=z_values,
            x_label=x_name,
            y_label=y_name,
            z_label=label,
            color_index=color_index,
        )

    def _surface_sample_count(self, controls: NumericalControls) -> int:
        return {
            "low": 40,
            "medium": 64,
            "high": 96,
        }.get(controls.resolution.lower(), 64)

    def _implicit_sample_count(self, controls: NumericalControls) -> int:
        return {
            "low": 18,
            "medium": 24,
            "high": 32,
        }.get(controls.resolution.lower(), 24)

    def _coerce_real_grid(
        self,
        sampled: Any,
        shape: tuple[int, ...],
        description: str,
    ) -> np.ndarray:
        array = np.asarray(sampled)
        if array.shape == ():
            array = np.full(shape, array, dtype=array.dtype if getattr(array, "dtype", None) is not None else np.float64)
        try:
            array = np.broadcast_to(array, shape)
        except ValueError as exc:
            raise SolverError(f"{description} could not be broadcast onto the plotting grid.") from exc

        if np.iscomplexobj(array):
            imag_max = float(np.nanmax(np.abs(np.imag(array)))) if array.size else 0.0
            if imag_max > 1e-9:
                raise SolverError(f"{description} becomes complex in the selected domain and cannot be rendered in 3D.")
            array = np.real(array)

        real_array = np.asarray(array, dtype=np.float64).copy()
        real_array[~np.isfinite(real_array)] = np.nan
        return real_array

    def _implicit_surface_points(
        self,
        x_values: np.ndarray,
        y_values: np.ndarray,
        z_values: np.ndarray,
        residual_values: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        point_x: list[float] = []
        point_y: list[float] = []
        point_z: list[float] = []

        for x_index in range(len(x_values) - 1):
            for y_index in range(len(y_values) - 1):
                for z_index in range(len(z_values) - 1):
                    cell = residual_values[x_index:x_index + 2, y_index:y_index + 2, z_index:z_index + 2]
                    if not np.all(np.isfinite(cell)):
                        continue
                    if float(np.min(cell)) <= 0.0 <= float(np.max(cell)):
                        point_x.append(float((x_values[x_index] + x_values[x_index + 1]) / 2.0))
                        point_y.append(float((y_values[y_index] + y_values[y_index + 1]) / 2.0))
                        point_z.append(float((z_values[z_index] + z_values[z_index + 1]) / 2.0))

        if len(point_x) > 12000:
            step = int(np.ceil(len(point_x) / 12000))
            point_x = point_x[::step]
            point_y = point_y[::step]
            point_z = point_z[::step]

        return (
            np.asarray(point_x, dtype=np.float64),
            np.asarray(point_y, dtype=np.float64),
            np.asarray(point_z, dtype=np.float64),
        )

    def _build_ode_plot_panes(
        self,
        bundle: OdeBundle,
        plot_commands: list[CommandNode],
        context: ScriptContext,
    ) -> tuple[PlotPane, PlotPane, PlaybackData | None]:
        main_traces: list[PlotTrace] = []
        secondary_traces: list[PlotTrace] = []
        secondary_vector_field = None

        for index, command in enumerate(plot_commands):
            if command.target_type in {
                "expression",
                "derivative",
                "integral",
                "real_part",
                "imaginary_part",
                "magnitude",
                "phase",
            } and command.target is not None:
                label, values = self._evaluate_ode_command(command, bundle, context)
                main_traces.append(PlotTrace(label, bundle.time, values, index))
            elif command.target_type == "phase_space" and bundle.phase_x is not None and bundle.phase_y is not None:
                secondary_traces.append(PlotTrace("phase trajectory", bundle.phase_x, bundle.phase_y, index))
            elif command.target_type == "vector_field" and bundle.vector_field is not None:
                secondary_vector_field = bundle.vector_field

        playback = None
        if bundle.time.size and (main_traces or secondary_traces):
            reference = main_traces[0] if main_traces else PlotTrace(
                "time",
                bundle.time,
                bundle.states[bundle.state_names[0]],
                0,
            )
            playback = PlaybackData(frame_axis=bundle.time, main_x=reference.x, main_y=reference.y)
            if secondary_traces and len(secondary_traces[0].x) == len(bundle.time):
                playback.secondary_x = secondary_traces[0].x
                playback.secondary_y = secondary_traces[0].y

        return (
            PlotPane(
                title="Time plot" if main_traces else "No explicit scalar plot requested",
                x_label=bundle.time_symbol.name if main_traces else "",
                y_label="Value" if main_traces else "",
                traces=main_traces,
            ),
            PlotPane(
                title="Phase / field" if secondary_traces or secondary_vector_field else "No explicit geometric plot requested",
                x_label=bundle.phase_labels[0] if bundle.phase_labels else "",
                y_label=bundle.phase_labels[1] if bundle.phase_labels else "",
                traces=secondary_traces,
                vector_field=secondary_vector_field,
            ),
            playback,
        )

    def _evaluate_ode_command(
        self,
        command: CommandNode,
        bundle: OdeBundle,
        context: ScriptContext,
    ) -> tuple[str, np.ndarray]:
        values = self._evaluate_ode_expression(command.target, bundle, context)
        label = format_expression(command.target)
        if command.target_type == "derivative":
            for _ in range(command.order or 1):
                values = np.gradient(values, bundle.time)
            label = f"d^{command.order or 1}/dt^{command.order or 1} {label}"
        elif command.target_type == "integral":
            values = cumulative_trapezoid(values, bundle.time, initial=0.0)
            label = f"Integral {label}"
        elif command.target_type == "real_part":
            values = np.real(values)
            label = f"Re({label})"
        elif command.target_type == "imaginary_part":
            values = np.imag(values)
            label = f"Im({label})"
        elif command.target_type == "magnitude":
            values = np.abs(values)
            label = f"|{label}|"
        elif command.target_type == "phase":
            values = np.angle(values)
            label = f"arg({label})"
        return label, np.asarray(values, dtype=np.float64)

    def _evaluate_ode_expression(
        self,
        target: ExpressionNode,
        bundle: OdeBundle,
        context: ScriptContext,
    ) -> np.ndarray:
        if isinstance(target, VariableNode) and target.name in bundle.states:
            return np.asarray(bundle.states[target.name], dtype=np.float64)

        expression = self._interpreter._to_sympy(target, context)
        state_symbols = {name: sp.Symbol(name) for name in bundle.states}
        substitutions = {
            function_term: state_symbols[function_term.func.__name__]
            for function_term in bundle.function_terms
        }
        expression = expression.subs(substitutions)
        arguments = [bundle.time_symbol]
        values = [bundle.time]
        for name, symbol in state_symbols.items():
            arguments.append(symbol)
            values.append(bundle.states[name])
        function = sp.lambdify(arguments, expression, modules=["numpy"])
        result = function(*values)
        return np.asarray(result, dtype=np.complex128 if np.iscomplexobj(result) else np.float64)

    def _analysis_lines_for_context(self, context: ScriptContext) -> list[str]:
        lines = self._analysis_engine.classify_equations(context.equations).summary_lines()
        requested = {command.target_type for command in context.commands if command.name in {"find", "analyze"}}
        if not requested and not context.equations and context.functions:
            requested = {"analyze"}
        scalar_target = self._first_scalar_expression(context)
        if scalar_target is not None and requested:
            expression, variable_names = self._resolve_plot_target(scalar_target, context, self._interpreter)
            if len(variable_names) == 1:
                report = self._analysis_engine.analyze_expression(
                    expression,
                    context.symbol_for(variable_names[0]),
                    include_roots="roots" in requested or "analyze" in requested,
                    include_extrema="extrema" in requested or "analyze" in requested,
                    include_periodicity="period" in requested or "analyze" in requested,
                    include_symmetry=True,
                )
                for line in report.summary_lines():
                    if line not in lines:
                        lines.append(line)
        return lines

    def _transformation_lines(self, context: ScriptContext) -> list[str]:
        lines: list[str] = []
        for command in context.commands:
            if command.name == "simplify":
                target = self._first_scalar_expression(context)
                if target is None:
                    continue
                expression, _ = self._resolve_plot_target(target, context, self._interpreter)
                lines.append(f"Simplified: {sp.simplify(expression)}")
            elif command.name == "convert" and command.target_type == "polar":
                try:
                    x_expression, y_expression, _ = self._infer_parametric_pair(context)
                    radius, angle = self._transformation_engine.convert_to_polar(x_expression, y_expression)
                    lines.append(f"Polar radius: {radius}")
                    lines.append(f"Polar angle: {angle}")
                except Exception:
                    lines.append("Polar conversion unavailable for the current script.")
            elif command.name == "convert" and command.target_type == "matrix_form":
                try:
                    unknowns = sorted(
                        {symbol for equation in context.equations for symbol in equation.free_symbols},
                        key=lambda symbol: symbol.name,
                    )
                    matrix_a, matrix_b = self._transformation_engine.convert_to_matrix_form(context.equations, unknowns)
                    lines.append(f"Matrix A: {matrix_a}")
                    lines.append(f"Matrix b: {matrix_b}")
                except Exception:
                    lines.append("Matrix-form conversion unavailable for the current script.")
            elif command.name == "convert" and command.target_type == "state_space":
                try:
                    derivative_terms = sorted(
                        {derivative for equation in context.equations for derivative in equation.atoms(sp.Derivative)},
                        key=str,
                    )
                    state_space = self._transformation_engine.convert_to_state_space(context.equations, derivative_terms)
                    for key, value in state_space.items():
                        lines.append(f"State-space: {key} = {value}")
                except Exception:
                    lines.append("State-space conversion unavailable for the current script.")
        return lines

    def _compose_textual_output(
        self,
        title: str,
        summary_lines: list[str],
        context: ScriptContext,
        *,
        extra_sections: list[str],
    ) -> str:
        constant_lines = [
            f"  {name} = {sp.simplify(value)}"
            for name, value in sorted(context.user_constants.items())
        ] or ["  (none)"]
        lines = [title, "", *summary_lines, "", "User constants:", *constant_lines]
        if extra_sections:
            lines.extend(["", *extra_sections])
        return "\n".join(lines)

    def _debug_sections(self, context: ScriptContext, solver_path: str) -> list[str]:
        if not context.settings.debug:
            return []
        lines = [f"Solver path: {solver_path}"]
        lines.extend(self._assumptions_engine.summarize(context.assumptions))
        if context.dependency_graph:
            lines.append("Dependencies:")
            for name in sorted(context.dependency_graph):
                lines.append(f"  {name} -> {', '.join(sorted(context.dependency_graph[name]))}")
        return lines

    def _first_scalar_expression(self, context: ScriptContext) -> ExpressionNode | None:
        for command in context.commands:
            if command.name == "plot" and command.target is not None and command.target_type in {
                "expression",
                "derivative",
                "integral",
                "real_part",
                "imaginary_part",
                "magnitude",
                "phase",
            }:
                return command.target
        if context.functions:
            return VariableNode(next(iter(context.functions)))
        return None

    def _infer_parametric_pair(self, context: ScriptContext) -> tuple[sp.Expr, sp.Expr, str]:
        mapping = self._equation_symbol_mapping(context)
        if "x" not in mapping or "y" not in mapping:
            raise SolverError("Parametric plotting requires expressions for both x and y.")
        symbols = sorted((mapping["x"].free_symbols | mapping["y"].free_symbols), key=lambda symbol: symbol.name)
        parameter_name = next(
            (symbol.name for symbol in symbols if symbol.name not in {"x", "y", "z"}),
            context.primary_independent_name(),
        )
        return mapping["x"], mapping["y"], parameter_name

    def _infer_implicit_expression(self, context: ScriptContext) -> tuple[sp.Expr, tuple[str, ...]]:
        for equation in context.equations:
            residual = sp.simplify(equation.lhs - equation.rhs)
            names = sorted(symbol.name for symbol in residual.free_symbols)
            if {"x", "y", "z"}.issubset(set(names)):
                return residual, ("x", "y", "z")
            if {"x", "y"}.issubset(set(names)):
                return residual, ("x", "y")
            if len(names) >= 3:
                return residual, tuple(names[:3])
            if len(names) >= 2:
                return residual, tuple(names[:2])
        raise SolverError("Implicit plotting requires a two- or three-variable equation.")

    def _marching_squares(
        self,
        x_values: np.ndarray,
        y_values: np.ndarray,
        z_values: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray]:
        x_segments: list[float] = []
        y_segments: list[float] = []
        for row in range(len(y_values) - 1):
            for col in range(len(x_values) - 1):
                corners = [
                    (x_values[col], y_values[row], z_values[row, col]),
                    (x_values[col + 1], y_values[row], z_values[row, col + 1]),
                    (x_values[col + 1], y_values[row + 1], z_values[row + 1, col + 1]),
                    (x_values[col], y_values[row + 1], z_values[row + 1, col]),
                ]
                intersections: list[tuple[float, float]] = []
                for start, end in ((0, 1), (1, 2), (2, 3), (3, 0)):
                    x0, y0, z0 = corners[start]
                    x1, y1, z1 = corners[end]
                    if z0 == z1:
                        continue
                    if (z0 <= 0 <= z1) or (z1 <= 0 <= z0):
                        ratio = abs(z0) / (abs(z0) + abs(z1))
                        intersections.append((x0 + (x1 - x0) * ratio, y0 + (y1 - y0) * ratio))
                if len(intersections) >= 2:
                    (x0, y0), (x1, y1) = intersections[:2]
                    x_segments.extend([x0, x1, np.nan])
                    y_segments.extend([y0, y1, np.nan])
        return np.asarray(x_segments, dtype=np.float64), np.asarray(y_segments, dtype=np.float64)

    def _build_second_order_events(
        self,
        context: ScriptContext,
        time_symbol: sp.Symbol,
        function_term: sp.Expr,
        position_symbol: sp.Symbol,
        velocity_symbol: sp.Symbol,
    ) -> tuple[list[Any], list[str]]:
        event_functions: list[Any] = []
        labels: list[str] = []
        substitutions = {
            function_term: position_symbol,
            sp.Derivative(function_term, time_symbol): velocity_symbol,
        }
        for command in context.commands:
            if command.name not in {"stop", "detect"} or command.target is None:
                continue
            expression = self._interpreter._to_sympy(command.target, context).subs(substitutions)
            evaluator = sp.lambdify((time_symbol, position_symbol, velocity_symbol), expression, modules=["numpy"])

            def event(t: float, state: np.ndarray, fn=evaluator) -> float:
                return float(fn(t, state[0], state[1]))

            event.terminal = command.name == "stop"  # type: ignore[attr-defined]
            event.direction = 0.0  # type: ignore[attr-defined]
            event_functions.append(event)
            labels.append(format_expression(command.target))
        return event_functions, labels

    def _build_first_order_events(
        self,
        context: ScriptContext,
        time_symbol: sp.Symbol,
        function_terms: list[sp.Expr],
        state_symbols: list[sp.Symbol],
    ) -> tuple[list[Any], list[str]]:
        event_functions: list[Any] = []
        labels: list[str] = []
        substitutions = {
            function_term: state_symbol
            for function_term, state_symbol in zip(function_terms, state_symbols)
        }
        for command in context.commands:
            if command.name not in {"stop", "detect"} or command.target is None:
                continue
            expression = self._interpreter._to_sympy(command.target, context).subs(substitutions)
            evaluator = sp.lambdify((time_symbol, *state_symbols), expression, modules=["numpy"])

            def event(t: float, state: np.ndarray, fn=evaluator) -> float:
                return float(fn(t, *state))

            event.terminal = command.name == "stop"  # type: ignore[attr-defined]
            event.direction = 0.0  # type: ignore[attr-defined]
            event_functions.append(event)
            labels.append(format_expression(command.target))
        return event_functions, labels

    def _resolve_plot_target(
        self,
        target: ExpressionNode,
        context: ScriptContext,
        interpreter: Interpreter,
    ) -> tuple[sp.Expr, tuple[str, ...]]:
        if isinstance(target, VariableNode) and target.name in context.functions:
            function = context.functions[target.name]
            if not function.parameters:
                return function.expression, (context.primary_independent_name(),)
            if len(function.parameters) > 2:
                raise SolverError(f"Function '{target.name}' has too many parameters for direct plotting.")
            return function.expression, tuple(function.parameters)

        if isinstance(target, VariableNode):
            mapping = self._equation_symbol_mapping(context)
            if target.name in mapping:
                expression = mapping[target.name]
                variable_names = tuple(symbol.name for symbol in sorted(expression.free_symbols, key=lambda symbol: symbol.name))
                return expression, variable_names or (context.primary_independent_name(),)

        expression = interpreter._to_sympy(target, context)
        free_symbols = tuple(symbol.name for symbol in sorted(expression.free_symbols, key=lambda symbol: symbol.name))
        return expression, free_symbols or (context.primary_independent_name(),)

    def _equation_symbol_mapping(self, context: ScriptContext) -> dict[str, sp.Expr]:
        mapping: dict[str, sp.Expr] = {}
        for equation in context.equations:
            if isinstance(equation.lhs, sp.Symbol) and equation.lhs not in equation.rhs.free_symbols:
                mapping[equation.lhs.name] = equation.rhs
            elif isinstance(equation.rhs, sp.Symbol) and equation.rhs not in equation.lhs.free_symbols:
                mapping[equation.rhs.name] = equation.lhs
        return mapping

    def _sample_expression(self, expression: sp.Expr, variable: sp.Symbol, x_values: np.ndarray) -> np.ndarray:
        function = sp.lambdify(variable, expression, modules=["numpy"])
        sampled = function(x_values)
        dtype = np.complex128 if np.iscomplexobj(sampled) else np.float64
        return np.asarray(sampled, dtype=dtype)

    def _resolve_initial_condition(self, context: ScriptContext, name: str, default: float) -> float:
        for key in (name, f"{name}0"):
            if key in context.user_constants:
                return float(sp.N(context.user_constants[key]))
        return default

    def _attempt_dsolve(
        self,
        equation: sp.Eq,
        initial_conditions: dict[sp.Expr, float] | None = None,
    ) -> str | None:
        try:
            solution = sp.dsolve(equation, ics=initial_conditions or None)
            return f"Symbolic solution:\n{sp.pretty(solution)}"
        except Exception:
            return None

    def _build_vector_field(
        self,
        x_values: np.ndarray,
        y_values: np.ndarray,
        builder: Any,
    ) -> VectorField:
        x_min, x_max = _expanded_bounds(x_values)
        y_min, y_max = _expanded_bounds(y_values)
        grid_x = np.linspace(x_min, x_max, 19, dtype=np.float64)
        grid_y = np.linspace(y_min, y_max, 19, dtype=np.float64)
        mesh_x, mesh_y = np.meshgrid(grid_x, grid_y)
        u_component, v_component = builder(mesh_x, mesh_y)
        magnitude = np.hypot(u_component, v_component)
        magnitude[magnitude == 0.0] = 1.0
        return VectorField(
            x=mesh_x,
            y=mesh_y,
            u=u_component / magnitude,
            v=v_component / magnitude,
        )


def _expanded_bounds(values: np.ndarray) -> tuple[float, float]:
    low = float(np.min(values))
    high = float(np.max(values))
    if np.isclose(low, high):
        pad = 1.0 if np.isclose(low, 0.0) else abs(low) * 0.25
        return low - pad, high + pad
    pad = 0.1 * (high - low)
    return low - pad, high + pad


class ChemistrYScriptEngine:
    def __init__(self) -> None:
        self._interpreter = Interpreter()
        self._solver = Solver()

    @property
    def examples(self) -> dict[str, str]:
        return EXAMPLE_SCRIPTS.copy()

    def execute(self, source: str) -> ScriptExecutionResult:
        tokens = Lexer(source).tokenize()
        program = Parser(tokens).parse()
        ast_text = format_program(program)
        context = self._interpreter.interpret(program)
        return self._solver.solve(source, tokens, ast_text, context)


__all__ = [
    "EXAMPLE_SCRIPTS",
    "Lexer",
    "Parser",
    "Interpreter",
    "ChemistrYScriptEngine",
    "PlotPane",
    "SurfacePlot",
    "SpatialTrace",
    "SpatialVectorField",
    "PlotTrace",
    "PlaybackData",
    "ScriptExecutionResult",
    "ScriptError",
    "LexerError",
    "ParserError",
    "InterpreterError",
    "SolverError",
]

