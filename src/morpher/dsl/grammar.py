"""The formal Lark grammar for the morpher DSL.

Ported from the earlier prototype's complete grammar with four corrections that
align it with the DSL spec:

1. Casting op keywords are ``cast`` / ``cast_safe`` / ``cast_default`` / ``as_is``
   (the prototype had ``safe_cast`` / ``default_cast`` and never wired ``as_is``
   into ``_casting_ops``).
2. ``TYPE_NAME`` gains ``unixtime_ms`` and ``unixtime_ns``.
3. ``double`` is kept as a lenient alias (mapped to FLOAT downstream).
4. Rule names (the ``-> name`` aliases) match the operation registry keys.

The ``unknown_*_op`` rules are the extension points: a directive followed by an
unrecognised name parses into an ``unknown_<type>_op`` tree, which the parser
resolves against registered custom operations.
"""

GRAMMAR = r"""
start: (configuration)* (instruction)*

CONFIGURATION_NAME: CNAME
CONFIGURATION_VALUE: /.+/
configuration: "#" CONFIGURATION_NAME ":" CONFIGURATION_VALUE


COMMENT: "--" [/.+/]
_SEPARATOR: " ." [WS]
FIELD_NAME: (CNAME ["."])+
FIELD_NAME_WITH_POINTER: FIELD_NAME ["$" INT]
_optional_quotes{val}: ["\""] val ["\""]
FUNCTION_NAME: (CNAME ["." | ":" | "<" | ">"])+
TYPE_NAME: "string" | "integer" | "decimal" | "float" | "double" | "timestamp" | "unixtime_ms" | "unixtime_ns" | "unixtime" | "boolean" | "json" | "date"

!_jsonpath: "$" JSONPATH_PART+
JSONPATH_PART:  ".." | "." | "[" | "]" | "'" | INT | ":" | "?" | "(" | ")" | _JSONPATH_NAME
_JSONPATH_NAME: /[A-Za-z_][A-Za-z0-9_]*/

_internal_part: _SEPARATOR (_pointer_ops | _transformation_ops | _naming_ops)
instruction: (take_op (_internal_part+ | ([_internal_part+] _SEPARATOR _casting_ops) )) | drop_op

take_op: "take" _optional_quotes{FIELD_NAME_WITH_POINTER} -> take_op
drop_op: "drop" _optional_quotes{FIELD_NAME} -> drop_op

_POINTER_DIRECTIVE: "#"
_pointer_ops: (full_op | partial_op | first_op | last_op | nth_op | unknown_pointer_op)
full_op.2: _POINTER_DIRECTIVE ["full"] -> full_op
partial_op.2: _POINTER_DIRECTIVE "partial" "[" (_optional_quotes{FIELD_NAME} [","])+ "]" -> partial_op
first_op.2: _POINTER_DIRECTIVE "first" -> first_op
last_op.2: _POINTER_DIRECTIVE "last" -> last_op
nth_op.2: _POINTER_DIRECTIVE "nth" SIGNED_INT -> nth_op
unknown_pointer_op: _POINTER_DIRECTIVE CNAME [FIELD_NAME | FIELD_NAME_WITH_POINTER | FUNCTION_NAME | SIGNED_INT] -> unknown_pointer_op

_TRANSFORMATION_DIRECTIVE: "!"
_transformation_ops: (id_op | extract_op | flatten_op | apply_op | lower_op | upper_op | unknown_transformation_op)
id_op.2: _TRANSFORMATION_DIRECTIVE ["id"] -> id_op
extract_op.2: _TRANSFORMATION_DIRECTIVE "extract" _optional_quotes{_jsonpath} -> extract_op
flatten_op.2: _TRANSFORMATION_DIRECTIVE "flatten" -> flatten_op
apply_op.2: _TRANSFORMATION_DIRECTIVE "apply" _optional_quotes{FUNCTION_NAME} -> apply_op
lower_op.2: _TRANSFORMATION_DIRECTIVE "lower" -> lower_op
upper_op.2: _TRANSFORMATION_DIRECTIVE "upper" -> upper_op
unknown_transformation_op: _TRANSFORMATION_DIRECTIVE CNAME -> unknown_transformation_op

_NAMING_DIRECTIVE: "@"
_naming_ops: (alias_op | prefix_op | suffix_op | split_op | unknown_naming_op)
alias_op: _NAMING_DIRECTIVE ["alias"] [_optional_quotes{FIELD_NAME}] -> alias_op
prefix_op.2: _NAMING_DIRECTIVE "prefix" _optional_quotes{FIELD_NAME} -> prefix_op
suffix_op.2: _NAMING_DIRECTIVE "suffix" _optional_quotes{FIELD_NAME} -> suffix_op
split_op.2: _NAMING_DIRECTIVE "split" -> split_op
unknown_naming_op: _NAMING_DIRECTIVE CNAME -> unknown_naming_op

_CASTING_DIRECTIVE.10: "^"
_casting_ops: (cast_op | cast_safe_op | cast_default_op | as_is_op | unknown_casting_op)
cast_op.2: _CASTING_DIRECTIVE ["cast"] TYPE_NAME -> cast_op
cast_safe_op.2: _CASTING_DIRECTIVE "cast_safe" TYPE_NAME -> cast_safe_op
cast_default_op.2: _CASTING_DIRECTIVE "cast_default" TYPE_NAME [_default_value] -> cast_default_op
as_is_op.2: _CASTING_DIRECTIVE "as_is" -> as_is_op
unknown_casting_op: _CASTING_DIRECTIVE CNAME -> unknown_casting_op

_default_value: ESCAPED_STRING | SIGNED_NUMBER | FIELD_NAME

%import common (SIGNED_INT, SIGNED_NUMBER, ESCAPED_STRING, WS, CNAME, INT)
%ignore WS
%ignore COMMENT
"""
