# The flasky Pygments style, based on the tango style.
from pygments.style import Style
from pygments.token import (
    Comment,
    Error,
    Generic,
    Keyword,
    Literal,
    Name,
    Number,
    Operator,
    Other,
    Punctuation,
    String,
    Whitespace,
)

_BLACK = "#000000"
_KEYWORD = "bold #004461"
_STRING = "#4e9a06"


class FlaskyStyle(Style):
    background_color = "#f8f8f8"
    default_style = ""

    styles = {
        Whitespace: "underline #f8f8f8",
        Error: "#a40000 border:#ef2929",
        Other: _BLACK,
        Comment: "italic #8f5902",
        Comment.Preproc: "noitalic",
        **dict.fromkeys(
            (
                Keyword,
                Keyword.Constant,
                Keyword.Declaration,
                Keyword.Namespace,
                Keyword.Pseudo,
                Keyword.Reserved,
                Keyword.Type,
                Operator.Word,
                Name.Tag,
            ),
            _KEYWORD,
        ),
        Operator: "#582800",
        Punctuation: "bold #000000",
        # Name.Class, Name.Function and the like are not told apart later in
        # the parsing, so they look like ordinary variables.
        **dict.fromkeys(
            (
                Name,
                Name.Class,
                Name.Constant,
                Name.Function,
                Name.Property,
                Name.Namespace,
                Name.Other,
                Name.Variable,
                Name.Variable.Class,
                Name.Variable.Global,
                Name.Variable.Instance,
                Literal,
                Literal.Date,
                Generic,
            ),
            _BLACK,
        ),
        Name.Attribute: "#c4a000",
        Name.Builtin: "#004461",
        Name.Builtin.Pseudo: "#3465a4",
        Name.Decorator: "#888",
        Name.Entity: "#ce5c00",
        Name.Exception: "bold #cc0000",
        Name.Label: "#f57900",
        Number: "#990000",
        **dict.fromkeys(
            (
                String,
                String.Backtick,
                String.Char,
                String.Double,
                String.Escape,
                String.Heredoc,
                String.Interpol,
                String.Other,
                String.Regex,
                String.Single,
                String.Symbol,
            ),
            _STRING,
        ),
        String.Doc: "italic #8f5902",
        Generic.Deleted: "#a40000",
        Generic.Emph: "italic #000000",
        Generic.Error: "#ef2929",
        Generic.Heading: "bold #000080",
        Generic.Inserted: "#00A000",
        Generic.Output: "#888",
        Generic.Prompt: "#745334",
        Generic.Strong: "bold #000000",
        Generic.Subheading: "bold #800080",
        Generic.Traceback: "bold #a40000",
    }
