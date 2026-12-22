<p align="center"><img src="../images/RRheader2.jpg"></p>

# Robot Raconteur Service Definition Standard

Version 0.9.2

http://robotraconteur.com

http://github.com/robotraconteur

Copyright &copy; 2020 Wason Technology, LLC

*Robot Raconteur is a communication framework designed for use with robotics, automation, building control, and internet of things applications.*

## Abstract

*Service Definitions* specify value, object, and other types for use with Robot Raconteur services using a simple Interface Definition Language (IDL). This IDL has been designed to be easy to parse while providing enough flexibility for sophisticated applications.

## Introduction

Robot Raconteur uses a highly specialized object and data model to implement a Remote Procedure Call (RPC) framework. (The object and data models are discussed in [Robot Raconteur Object Protocol Specification](object_protocol.md) and [Robot Raconteur Value Types Specification](value_types.md).) The framework allows for a service to define object and data types, extending the capabilities of Robot Raconteur. It also allows for these object and data types to be shared between services by `importing` types. These types are defined in plain text *Service Definition* files using a simple Interface Definition Language (IDL). This IDL allows for defining variations of the following types:

* `constant`
* `enum`
* `exception`
* `struct`
* `pod`
* `namedarray`
* `object`

*Service Definition* files stored in a filesystem shall have the extension `.robdef`.

The remainder of this document will define the contents and syntax of a *Service Definition* file.


### Grammar Notation

The syntax of *Service Definition* files is specified by a context-free grammar written in the Extended Backus-Naur Form (EBNF) notation defined in section 6 of the [W3C XML 1.0 specification](https://www.w3.org/TR/xml/#sec-notation). Each rule defines one symbol:

    symbol ::= expression

| Expression | Matches |
| ---------- | ------- |
| `'text'` | The literal text, case sensitive |
| `[a-zA-Z]` | Any one character in the listed ranges |
| `[^"\]` | Any one character not listed |
| `#xN` | The character with hexadecimal code point `N` |
| `A B` | `A` followed by `B` |
| `A \| B` | `A` or `B` |
| `A - B` | Any text that matches `A` but does not match `B` |
| `A?` | `A` or nothing |
| `A*` | Zero or more occurrences of `A` |
| `A+` | One or more occurrences of `A` |
| `(A B)` | Grouping |
| `/* ... */` | Comment |

Rules are of two kinds:

* **Lexical rules** have names in `UPPER_CASE`. They match a contiguous run of characters, and blanks may not appear inside them. For example, the type `double[6,6]{list}` is a single `VALUE_TYPE` and may not be written `double [6,6] {list}`.
* **Syntactic rules** have names in `lower_case`. Blanks may appear between their parts only where the rule includes `S`.

Keywords (see [Keywords](#keywords)) match whole words only: a keyword does not match when it is immediately followed by a letter, digit, or underscore. For example, `int32x` is a name and not the keyword `int32` followed by `x`.

The grammar applies to the text produced by the line processing rules in [Lines](#lines). The start symbol is `robdef`, defined in [Full Service Definition Syntax](#full-service-definition-syntax).

The grammar is also published as a single file, [`grammar/service_definition.ebnf`](../grammar/service_definition.ebnf). The rules in this document and in that file are identical and appear in the same order. A checker that applies the grammar to `.robdef` files is provided as [`grammar/robdef_check.py`](../grammar/robdef_check.py).

## Character Set

Service Definition files shall consist only of printable ASCII characters (`#x20` through `#x7E`), horizontal tab (`#x9`), carriage return (`#xD`), and line feed (`#xA`).

Either UNIX (`#xA`) or Windows (`#xD #xA`) line ending styles may be used. Line ending style must be consistent within a file.

## Lines

Each line is a statement. Statements must be contained in one line, and more than one statement may not exist on the same line. Lines may be continued with a backslash `\` at the end of the line.

Before the grammar is applied, the file is processed as follows:

1. The file is split into physical lines at each line ending.
2. Comment lines and documentation comment lines (see [Comments](#comments)) are removed.
3. A line that ends with a backslash `\` is joined with the physical line that follows it. The backslash is replaced with a single blank. This is repeated while the joined line ends with a backslash. The line that follows a backslash is joined as is, even if it would otherwise be a comment line. A backslash must not end the last line of the file.
4. Blanks (spaces and tabs) at the beginning and end of each line are removed.
5. Empty lines are removed.
6. Each remaining line is terminated by a single line feed, `NL`.

The grammar describes the result of these steps.

## Comments

A line whose first non-blank character is `#` is a comment line. Comments must begin at the start of the line or after blanks. They shall not begin after a statement on the same line.

### Documentation Comments

All declarations in service definitions except for `stdver`, `import`, `using`, and `implements` may be preceded with documentation comment blocks. A documentation comment line is a line whose first non-blank characters are `##`. The text following `##` on the line is a line of documentation. Consecutive documentation comment lines form a documentation comment block, which is attached to the next declaration.

* Blank lines may exist between the documentation block and the declaration.
* A single pound sign comment line clears the documentation block.
* A documentation comment line that follows a blank line starts a new documentation block, replacing the previous one.

Documentation comments do not affect the syntax of the *Service Definition*.

## Keywords

The following keywords are reserved:

```ebnf
KEYWORD        ::= 'object' | 'end' | 'option' | 'service' | 'struct' | 'import'
                 | 'implements' | 'field' | 'property' | 'function' | 'event'
                 | 'objref' | 'pipe' | 'callback' | 'wire' | 'memory' | 'void'
                 | 'int8' | 'uint8' | 'int16' | 'uint16' | 'int32' | 'uint32'
                 | 'int64' | 'uint64' | 'single' | 'double' | 'string'
                 | 'varvalue' | 'varobject' | 'exception' | 'using' | 'constant'
                 | 'enum' | 'pod' | 'namedarray' | 'cdouble' | 'csingle' | 'bool'
                 | 'stdver'
```

## Numeric Literals

Numeric literals are used in *Service Definition* files in specific places, such as constant declarations. Integers, positive integers, and floating point rationals are available for use. Integers may sometimes be in hexadecimal form.

* `POS_INT` is a positive decimal integer.
* `INT` is a decimal integer.
* `HEX_INT` is a hexadecimal integer.
* `INT_LITERAL` is a hexadecimal or decimal integer.
* `FLOAT` is a floating point rational. Every decimal integer is also a valid `FLOAT`.
* `NUMBER` is any supported numeric literal.

```ebnf
POS_INT        ::= [1-9] [0-9]*
INT            ::= [+-]? ('0' | POS_INT)
HEX_INT        ::= [+-]? '0x' [0-9a-fA-F]+
INT_LITERAL    ::= HEX_INT | INT
FLOAT          ::= [+-]? (('0' | POS_INT) ('.' [0-9]*)? | '.' [0-9]+) ([eE] [+-]? [0-9]+)?
NUMBER         ::= HEX_INT | FLOAT
```

**All overflows or underflows shall be treated as errors.**

## Whitespace

Spaces and tabs are considered "blank" characters. `S` is a run of one or more blanks. `NL` is the line feed that terminates each line after line processing.

```ebnf
S              ::= [ #x9]+
NL             ::= #xA
```

## Names

User-defined names are used throughout *Service Definition* files. These names must:

* Contain only letters, numbers, and underscores
* Not begin with a number
* Not begin or end with an underscore
* Not begin with "rr" or "robotraconteur" in any upper and lower case combination
  * In a service name, this rule and the `get_`, `set_`, and `async_` rule apply to the first segment only; later segments are exempt. Service names starting with `RobotRaconteurTestService` or equal to `RobotRaconteurServiceIndex` are reserved for Robot Raconteur and exempt from the rules on reserved prefixes
* Not begin with `get_`, `set_`, or `async_` in any upper and lower case combination
* Not be `this`, `self`, or `Me`
* Not be a keyword

The grammar enforces the character, underscore, and keyword rules. The remaining rules are checked during [Service Definition Verification](#service-definition-verification).

```ebnf
IDENTIFIER     ::= [a-zA-Z] ([a-zA-Z0-9_]* [a-zA-Z0-9])?
NAME           ::= IDENTIFIER - KEYWORD
```

## Service Definition Name

*Service Definitions* names allow multiple Robot Raconteur style names separated by periods. This allows for namespacing. An example of a service name is `com.robotraconteur.geometry`, which defines geometry data types necessary for robotics computations.

```ebnf
SERVICE_NAME   ::= NAME ('.' NAME)*
```

Service names ending with `_signed` are reserved.

## Fully Qualified Names

Names that are imported from other *Service Definitions* are qualified by prefixing the name with the *Service Definition* name separated by a dot. An example of a fully qualified name is `com.robotraconteur.geometry.Vector3`.

```ebnf
QUALIFIED_NAME ::= NAME ('.' NAME)+
```

## Types

Robot Raconteur uses *value* and *reference* types. *Value* types are always passed by value. This means that the contents of the value type are *copied* to another node when transmitted to another node. Objects in Robot Raconteur are *reference* types, meaning they are always passed by *reference* and are not copied between nodes. The *Object Reference* (or *Proxy*) is used to communicate with the object using RPC from other nodes.

### Value Types

*Value* types are used to store and communicate data. Robot Raconteur supports the following data types:

#### Primitives

Primitives are provided by Robot Raconteur and are used by themselves or combined to create other more complex types. They typically directly correspond to primitive types in other computer languages.

The following primitive types are supported:

| Type  |  Bytes/Element | Description |
| ----- | -------------- | ----------- |
| `void` | 0 | Void |
| `double` | 8 | Double precision floating point |
| `single` | 4 | Single precision floating point |
| `int8` | 1 | Signed 8-bit integer |
| `uint8` | 1 | Unsigned 8-bit integer |
| `int16` | 2 | Signed 16-bit integer |
| `uint16` | 2 | Unsigned 16-bit integer |
| `int32` | 4 | Signed 32-bit integer |
| `uint32` | 4 | Unsigned 32-bit integer |
| `int64` | 8 | Signed 64-bit integer |
| `uint64` | 8 | Unsigned 64-bit integer |
| `string` | 1 | UTF-8 string |
| `cdouble` | 16 | Complex double precision floating point |
| `csingle` | 8 | Complex single precision floating point |
| `bool` | 1 | Logical boolean |

The *numeric* primitives are all primitives except `void` and `string`: the integer and floating point types, `cdouble`, `csingle`, and `bool`.

*Primitives are non-nullable*
*`void` can only be used for returns from functions*

#### Structures

Structures are user-defined data types specified in *Service Definition* files. Structures vary in size, and contain named fields of any valid Robot Raconteur data type.

Structure types are assigned a name in *Service Definition* files.

*Structures are nullable*

#### Pods

Pods are user-defined data types similar to structures, but are more restricted to ensure that they have constant (or maximum) size. "Pod" is short for "Plain-old-data". Pods are can be thought of as data that can be stored in contiguous memory, such as a C structure array.

Pods may contain:

* numeric primitives
* numeric primitive fixed-length arrays
* numeric primitive limited-size arrays
* numeric multi-dimensional fixed-size arrays
* pods
* pods fixed-length arrays
* pods limited-size arrays
* pod multi-dimensional fixed-size arrays
* named arrays
* named array fixed-length arrays
* named array limited-size arrays
* named array multi-dimensional fixed-size arrays

Recursive types are not allowed.

Pod types are assigned a name in *Service Definition* files.

*Pods are non-nullable*

*All fields in pods are non-nullable*

#### Named Array

Named arrays are user-defined numeric arrays where each position of the array has a special meaning. For instance, A three element vector may be thought of a on array with three elements, or as a structure with fields (x,y,z). Named arrays are a union type allowing an array to be viewed as either an array or a structure.

Named arrays may contain:

* numeric primitives
* numeric primitive fixed-length arrays
* named arrays
* named arrays fixed-length arrays

Recursive types are not allowed.

Named array types are assigned a name in *Service Definition* files.

*Named arrays are non-nullable.*

*All fields in named arrays are non-nullable.*

*All elements in a named array must have the same primitive type.*

#### Arrays

Arrays are a single-dimensional indexed sequence of values. *Numeric primitives*, *Pods*, and *Named Arrays* can be arrays. *strings*, *varvalues*, *structures*, and *containers* cannot be arrays.

Arrays can be variable length, variable length with a maximum length, or have a fixed length.

#### Multi-dimensional Arrays

*Multi-dimensional arrays* are arrays that have *n* dimensions instead of one dimension as in standard arrays. *Multi-dimensional arrays* are typically stored in *Fortran*  (column-major) order, with the dimensions stored separately from the array. *Multi-dimensional arrays* can either be variable sized or fixed sized.

#### Container Types

*Container Types* allow for a collection of values to be stored. Robot Raconteur supports *Maps* with `int32` or `string` keys, and *Lists*. Any valid *primitive*, *structure*, *pod*, *namedarray*, and *array* can be stored in a container type. Containers cannot directly contain another container type.

#### Variant Types

A *variant* is a wildcard type that can take any valid Robot Raconteur type. The `varvalue` keyword is used to specify a variant value type. A `varvalue` cannot be an array or a multi-dimensional array. A sequence of variants is stored in a container, such as `varvalue{list}`.

### Object Types

Objects are user-defined types that contain members. Supported member types are `property`, `function`, `event`, `objref`, `pipe`, `callback`, `wire`, and memory. See [Robot Raconteur Object Protocol](object_protocol.md) for more details. Objects may also *implement* other objects to allow for polymorphism through inheritance.

Objects allow *polymorphism* using inheritance, meaning that any object that implements a given type can be treated as that type. While objects are typically strongly typed, the `varobject` keyword can be used to specify a wildcard type.

Object types can only be used with `objref` member declarations. When used with an `objref`, object types can be used as variable length arrays and maps.

### Type Syntax

The following syntaxes are valid for specifying a data type in a declaration:

Type with no array or container:

    type_name

Type with array of unspecified length:

    type_name[]

Type with array of specific length, where `array_length` must be a positive integer:

    type_name[array_length]

Type with array of maximum length, where `array_max_length` must be a positive integer:

    type_name[array_max_length-]

Multi-dimensional array with fixed dimensions, where each dimension must be a positive integer. Any number of dimensions may be given:

    type_name[dim1,dim2]
    type_name[dim1,dim2,dim3]

Multi-dimensional array with a single fixed dimension, written with a trailing comma. This is a multi-dimensional array, not a single-dimensional array. A trailing comma is only allowed when there is one dimension:

    type_name[dim1,]

Multi-dimensional array with variable dimensions:

    type_name[*]

Type with list container:

    type_name{list}

Type with map container using `int32` keys:

    type_name{int32}

Type with map container using `string` keys:

    type_name{string}

Containers may also be combined with arrays, for example:

    type_name[]{list}

If a `struct`, `object`, `pod` or `namedarray` is imported (and does not have a `using` declaration), the fully qualified name must be used for `type_name`. For example, `com.robotraconteur.geometry.Vector3` is the fully qualified `type_name` for `Vector3`. Fully qualified names follow all of the above syntax rules for arrays and containers.

The type syntax is defined by the following rules. A type is always a single lexical token and may not contain blanks.

* `MULTI_DIMS` is the list of dimensions of a fixed size multi-dimensional array.
* `BASE_TYPE` is the `type_name`: a primitive other than `void`, `varvalue`, or a local or fully qualified user-defined type name.
* `VALUE_TYPE` is the general type used by fields, properties, parameters, pipes, wires, and callback returns.
* `GENERATOR_TYPE` is a type with a `{generator}` container, used by the last parameter of a generator function.
* `RETURN_TYPE` is a function return type, which may be `void` or have a `{generator}` container.
* `POD_FIELD_TYPE`, `NAMEDARRAY_FIELD_TYPE`, `OBJREF_TYPE`, and `MEMORY_TYPE` are the restricted types used by pod fields, named array fields, `objref` members, and `memory` members.

```ebnf
INT_TYPE       ::= 'int8' | 'uint8' | 'int16' | 'uint16' | 'int32' | 'uint32'
                 | 'int64' | 'uint64'
FLOAT_TYPE     ::= 'single' | 'double'
BASE_TYPE      ::= INT_TYPE | FLOAT_TYPE | 'cdouble' | 'csingle' | 'bool'
                 | 'string' | 'varvalue' | SERVICE_NAME
MULTI_DIMS     ::= POS_INT ',' (POS_INT (',' POS_INT)*)?
ARRAY          ::= '[' (MULTI_DIMS | POS_INT '-'? | '*')? ']'
CONTAINER      ::= '{' ('list' | 'int32' | 'string') '}'
VALUE_TYPE     ::= BASE_TYPE ARRAY? CONTAINER?
GENERATOR_TYPE ::= BASE_TYPE ARRAY? '{generator}'
RETURN_TYPE    ::= 'void' | BASE_TYPE ARRAY? (CONTAINER | '{generator}')?
POD_FIELD_TYPE ::= BASE_TYPE ('[' (MULTI_DIMS | POS_INT '-'?) ']')?
NAMEDARRAY_FIELD_TYPE ::= BASE_TYPE ('[' POS_INT ']')?
OBJREF_TYPE    ::= ('varobject' | SERVICE_NAME) ('[]' | '{int32}' | '{string}')?
MEMORY_TYPE    ::= BASE_TYPE '[' '*'? ']'
```

The grammar restricts the array and container forms allowed in each context. Which base types are allowed in each context (for example, that pod fields must be numeric, pod, or named array types) is checked during [Service Definition Verification](#service-definition-verification).

## Service Definition Contents

*Service Definitions* contain a list declarations, with each declaration on a separate line. For the user-defined types `enum`, `struct`, `pod`, `namedarray`, and `object`, declarations can be grouped together to form *block* declarations. *Block* declarations are begun with one of the block type keywords, and terminated with the `end` keyword.

*Comments are ignored by the parser and do not affect the following rules on service definition contents.*

All high level names must be unique. All names within a block declaration must be unique.

### Service Name

The first declaration in a *Service Definition* must be the name of the service.

```ebnf
service        ::= 'service' S SERVICE_NAME NL
```

This declaration must only appear once.

### Standard Version

The *Service Definition* standard version should follow the *Service Name*. It is the minimum version of Robot Raconteur required to use the service definition, and implementations shall reject a service definition with a greater `stdver` than their own version. It must be 0.9 or greater; a smaller value is a parse error. Some rules of this document depend on the `stdver`, as noted where they apply. A service definition without `stdver` has no minimum version and is parsed as predating 0.9.2, so the deprecated syntax below is accepted with a warning.

```ebnf
stdver         ::= 'stdver' S VERSION NL
VERSION        ::= [0-9]+ '.' [0-9]+ ('.' [0-9]+)?
```

This declaration must only appear once.

### Imports

*Service definitions* can *import* other service definitions. The contents of the other *Service Definitions* can be accessed using fully qualified names or with `using` statements.

```ebnf
import         ::= 'import' S SERVICE_NAME NL
```

This declaration can appear multiple times. Each import should name a different service definition. A repeated import should produce a warning, and the definition is imported once.

### Using

Using declarations allow for imported types to be used without fully qualifying the type name. Using declarations can either use the unqualified name of the type, or use `as` to rename the type locally (create an alias).

```ebnf
using          ::= 'using' S QUALIFIED_NAME (S 'as' S NAME)? NL
```

This declaration can appear multiple times with unique types. A single type cannot be aliased more than once with different local names.

### Constants

Constants are real numbers, real numeric arrays (single dimensional), or strings that have a fixed value and an assigned name.

Strings allow JSON character escape sequences. A string may contain only printable ASCII characters; any other character, including tab, must be written as an escape sequence.

Constant structures can be declared with fields pointing to other constants defined in the same scope: constants at service definition scope for a constant at service definition scope, and constants of the same block for a constant in a block. Imported constants cannot be used. Each `struct_field_value` gives the field name, followed by the name of the constant.

```ebnf
constant       ::= 'constant' S constant_value NL
constant_value ::= INT_TYPE S NAME S INT_LITERAL
                 | FLOAT_TYPE S NAME S FLOAT
                 | INT_TYPE '[]' S NAME S '{' S? int_list? S? '}'
                 | FLOAT_TYPE '[]' S NAME S '{' S? float_list? S? '}'
                 | 'string' S NAME S STRING
                 | 'struct' S NAME S '{' S? struct_field_list? S? '}'
int_list       ::= INT_LITERAL (S? ',' S? INT_LITERAL)*
float_list     ::= FLOAT (S? ',' S? FLOAT)*
struct_field_list ::= struct_field_value (S? ',' S? struct_field_value)*
struct_field_value ::= NAME S? ':' S? NAME
STRING         ::= '"' (ESCAPE | [^"\#x9])* '"'
ESCAPE         ::= '\' (["\/bfnrt] | 'u' [0-9a-fA-F] [0-9a-fA-F] [0-9a-fA-F] [0-9a-fA-F])
```

### Exceptions

User-defined *exception* types can be defined in *service definitions*. User-defined exceptions are aliases to `RobotRaconteurRemoteException`.

```ebnf
exception      ::= 'exception' S NAME NL
```

### Enumerations

Enumerations are aliases to `int32`. They may be used with containers but may not be used in arrays.

Enumerations declarations are block types, meaning they combine multiple declarations. Enumerations begin with the keyword `enum` followed by the name of the enumeration. Next, the elements defined by the enumeration. Finally, the enumeration is closed using the `end` keyword on the last line by itself. Blank lines and comment lines are ignored.

Enumeration values must satisfy the following rules:

* Value must be within the valid range for an `int32`
* Value must be specified as a decimal or hexadecimal literal (using `0x` prefix notation and [0-9a-fA-F] characters)
* Decimal and hexadecimal may be specified as negative using dash symbol as prefix
* Values must be unique within the enumeration
* The first element must be given a value explicitly
* Elements may be directly specified using an equal symbol, or will be implicitly set by incrementing the previous element by one
* All elements must be separated by commas. A comma must be on the same line as the element before it.
* Elements may be on one or more lines

```ebnf
enum           ::= 'enum' S NAME NL
                   enum_first_value (S? ',' (S | NL)* enum_value)* NL
                   'end' NL
enum_first_value ::= NAME S? '=' S? INT_LITERAL
enum_value     ::= NAME (S? '=' S? INT_LITERAL)?
```

### Modifiers

*Modifiers* may optionally be applied to *structure* fields, *pod* fields, *namedarray* fields, and *object* members. A list of modifiers is declared between square brackets, separated by commas, on the same line after the declaration of the *field* or *member*. The modifier list must be separated from the declaration by at least one blank. Modifiers may either be a single word, such as `readonly`, or may contain parameters between parentheses, such as `mymodifier(10,34.4,myconstant)`. Parameters must be a constant integer scalar, a constant float scalar, or the name of a constant declared in the same scope. Currently used modifier names include `readonly`, `writeonly`, `unreliable`, `urgent`, `perclient`, `nolock`, `nolockread`, `actuates`, and `influences`. A field or member may have at most 32 modifiers, and a modifier may have at most 16 parameters (see [Limits](#limits)).

```ebnf
modifiers      ::= '[' S? modifier (S? ',' S? modifier)* S? ']'
modifier       ::= NAME ('(' S? modifier_param (S? ',' S? modifier_param)* S? ')')?
modifier_param ::= NUMBER | NAME
```

#### Physical Action Modifiers

The `actuates` and `influences` modifiers describe the physical effect of using a member. They are semantic: they do not change the protocol or the behavior of the member. They allow clients, user interfaces, and automated agents to identify members that may cause physical action, for example to ask an operator for confirmation before using them.

* `actuates`: Using the member may cause the device, or equipment the device controls, to physically act. Physical action includes motion, gripping, switching an output, and applying energy. Members that start an operation that later causes physical action, such as a generator function that executes a trajectory or a wire that receives setpoints, are `actuates` members. Members that stop physical action, such as a halt function, are not `actuates` members.
* `influences`: Using the member changes whether or how the device will physically act, without causing physical action itself. Examples include selecting a command mode, enabling drive power, resetting errors, and changing a speed limit or a payload model. Settings that do not affect physical action are not `influences` members.

These modifiers apply to the write direction of a member: setting a property, writing a wire, pipe, or memory, and calling a function. They may be used with *property*, *function*, *pipe*, *wire*, and *memory* members, and should not be used with members declared `readonly`. A member may have both modifiers.

An object that uses these modifiers on any member is *classified*, and should use them on every member that actuates or influences. A member without these modifiers in a classified object is declared not to cause or influence physical action. If an object does not use these modifiers on any member, its members are unclassified, and the absence of the modifiers does not indicate that they do not cause physical action. How clients treat members of unclassified objects is defined by the client.

These modifiers are not safety functions. They must not be relied upon to provide safety, and are not a replacement for safety-rated stops, interlocks, or risk assessment.

### Structures

Structure declarations are block types, meaning they combine multiple declarations. Structures begin with the keyword `struct` followed by the name of the structure type. The next lines define the *fields* of the structure. Finally, the struct is closed using the `end` keyword on its own line. Blank lines and comment lines are ignored.

The lines following the first line contain one or more *field* declarations. *Field* declarations begin with the keyword `field`, followed by the data type of the field, and finally the name of the *field*. *Fields* may optionally have modifiers following the name contained between in square brackets, with each modifier separated by commas.

Constants may be declared before fields using the same syntax as at *service definition* scope.

```ebnf
struct         ::= 'struct' S NAME NL constant* struct_field+ 'end' NL
struct_field   ::= 'field' S VALUE_TYPE S NAME (S modifiers)? NL
```

### Pods

Pod declarations are block types, meaning they combine multiple declarations. Pods begin with the keyword `pod` followed by the name of the pod type. The next lines define the *fields* of the pod. Finally, the pod is closed using the `end` keyword on its own line. Blank lines and comment lines are ignored.

The lines following the first line contain one or more *field* declarations, with the same form as *structure* fields. *Pods* have constrained type requirements: *pod* fields may not use variable length arrays, variable size multi-dimensional arrays, or containers.

Constants may be declared before fields using the same syntax as at *service definition* scope.

```ebnf
pod            ::= 'pod' S NAME NL constant* pod_field+ 'end' NL
pod_field      ::= 'field' S POD_FIELD_TYPE S NAME (S modifiers)? NL
```

### Named array

Named array declarations are block types, meaning they combine multiple declarations. Named arrays begin with the keyword `namedarray` followed by the name of the named array type. The next lines define the *fields* of the named array. Finally, the namedarray is closed using the `end` keyword on its own line. Blank lines and comment lines are ignored.

The lines following the first line contain one or more *field* declarations, with the same form as *structure* fields. *Named arrays* have constrained type requirements: *named array* fields may only be scalars or fixed length single dimensional arrays.

Constants may be declared before fields using the same syntax as at *service definition* scope.

```ebnf
namedarray     ::= 'namedarray' S NAME NL constant* namedarray_field+ 'end' NL
namedarray_field ::= 'field' S NAMEDARRAY_FIELD_TYPE S NAME (S modifiers)? NL
```

### Objects

Object declarations are block types, meaning they combine multiple declarations. Objects begin with the keyword `object` followed by the name of the object type. Next, `constant` and `implements` declarations may appear in any order. These are followed by one or more *member* declarations. Finally, the object is closed using the `end` keyword on its own line. Blank lines and comment lines are ignored.

*Member* declarations may be one of eight member types. Each type has its own syntax, described in the following subsections. Functions, events, and callbacks take a parenthesized parameter list. The parameter list must immediately follow the member name, with no blank in between.

```ebnf
object         ::= 'object' S NAME NL (constant | implements)* member+ 'end' NL
member         ::= property | function | event | objref | pipe | callback
                 | wire | memory
parameters     ::= parameter (S? ',' S? parameter)*
parameter      ::= VALUE_TYPE S NAME
```

#### Properties

```ebnf
property       ::= 'property' S VALUE_TYPE S NAME (S modifiers)? NL
```

Currently used modifiers for properties are `readonly`, `writeonly`, `perclient`, `urgent`, `nolock`, `nolockread`, `actuates`, and `influences`.

#### Functions

Function declarations may be non-generator or generator functions. A function is a generator function if the last parameter or the return type has a `{generator}` container type. Only the last parameter may have a `{generator}` container type.

```ebnf
function       ::= 'function' S RETURN_TYPE S NAME
                   '(' S? function_params? S? ')' (S modifiers)? NL
function_params ::= (parameter S? ',' S?)* (parameter | generator_parameter)
generator_parameter ::= GENERATOR_TYPE S NAME
```

Currently used modifiers for functions are `urgent`, `nolock`, `actuates`, and `influences`.

#### Events

```ebnf
event          ::= 'event' S NAME '(' S? parameters? S? ')' (S modifiers)? NL
```

Currently the `urgent` modifier may be used with events.

#### Objref

Objref declarations use a subset of standard *type* syntax: an object type name or `varobject`, optionally followed by `[]`, `{int32}`, or `{string}`.

```ebnf
objref         ::= 'objref' S OBJREF_TYPE S NAME (S modifiers)? NL
```

Currently no modifiers are used with objrefs.

#### Pipe

```ebnf
pipe           ::= 'pipe' S VALUE_TYPE S NAME (S modifiers)? NL
```

Currently used modifiers for pipes are `readonly`, `writeonly`, `unreliable`, `nolock`, `actuates`, and `influences`.

#### Callback

Callbacks may not be generator functions.

```ebnf
callback       ::= 'callback' S ('void' | VALUE_TYPE) S NAME
                   '(' S? parameters? S? ')' (S modifiers)? NL
```

Currently used modifiers for callbacks are `urgent`.

#### Wire

```ebnf
wire           ::= 'wire' S VALUE_TYPE S NAME (S modifiers)? NL
```

Currently used modifiers for wires are `readonly`, `writeonly`, `nolock`, `actuates`, and `influences`.

#### Memory

Memory declarations use a subset of standard *type* syntax: `[]` for a single dimensional memory, or `[*]` for a multi-dimensional memory. The base type must be a number, pod, or named array.

```ebnf
memory         ::= 'memory' S MEMORY_TYPE S NAME (S modifiers)? NL
```

Currently used modifiers for memories are `readonly`, `writeonly`, `nolock`, `nolockread`, `actuates`, and `influences`.

#### Implements

```ebnf
implements     ::= 'implements' S SERVICE_NAME NL
```

#### Constant

Constants may appear using the same syntax as at *service definition* scope.

### Deprecated syntax

* Older versions of Robot Raconteur used the `option` keyword. This is now deprecated. It should generate a warning and be ignored for service definitions with `stdver` less than 0.9.2, and is rejected for `stdver` 0.9.2 and higher. The exception is `option version`, which sets the standard version for service definitions without `stdver`; it must not be used together with `stdver`.
* Older versions of Robot Raconteur include the type of block declaration with end, for example the `end` declaration for a structure would be `end struct` and the `end` declaration for `end object`. This is now deprecated and should be rejected for service definitions with `stdver` 0.9.2 and higher.

The grammar does not include deprecated syntax.

### Full Service Definition Syntax

A *service definition* (containing no deprecated syntax) must match the `robdef` rule after line processing. Declarations must appear in the following order:

1. `service`
2. `stdver`
3. `import` declarations
4. `using` declarations
5. `constant`, `exception`, and `enum` declarations, in any order
6. `struct`, `pod`, `namedarray`, and `object` declarations, in any order

```ebnf
robdef         ::= service stdver? import* using*
                   (constant | exception | enum)*
                   (struct | pod | namedarray | object)*
```

## Limits

Service definitions are often received from other nodes, and are parsed and verified before they are used. To keep that work bounded, a service definition must not exceed the following limits. They are far larger than any practical service definition needs. A parser or verifier shall reject a service definition that exceeds them.

| Limit | Maximum |
| ----- | ------- |
| Modifiers on one field or member | 32 |
| Parameters of one modifier | 16 |
| `import` statements in one service definition | 128 |
| Declarations at service definition scope (`using`, `constant`, `exception`, `enum`, `struct`, `pod`, `namedarray`, and `object` combined) | 256 |
| Fields, members, constants, or enumeration values in one block (`struct`, `pod`, `namedarray`, `object`, or `enum`) | 512 |
| Fields, members, and function, event, and callback parameters in one service definition | 2048 |
| Length of a chain of declarations that each use the next: pods or named arrays used as field types; constant structures that refer to constant structures; imports; or implemented objects | 64 |
| Service definitions verified together (a service definition and the service definitions it imports, directly or indirectly) | 1024 |

## Service Definition Verification

The following rules must be verified after a *Service Definition* has been parsed:

* Names must be valid as described in the [Names](#names) section, including the rules on the `rr`, `robotraconteur`, `get_`, `set_`, and `async_` prefixes and the reserved names `this`, `self`, and `Me`
* The service name follows the rules in [Names](#names) and [Service Definition Name](#service-definition-name), including the reserved `_signed` suffix
* Service definition scope level names including the names of structs, pods, namedarrays, objects, exceptions, constants, enums, and using aliases, must be unique
* Block scope names including the names of constants, fields, members, and enumeration values must be unique within the block. They are not required to be unique against service definition scope names.
* Enumeration values must be unique within the enumeration
* Parameter names of a function, event, or callback must be unique
* Modifiers are valid and are unique, or have unique parameters if the modifier name is repeated. Unknown modifiers should be ignored and a warning generated. Modifier parameters that are names must refer to constants declared in the same scope.
* All imported service definitions and service definition types are available
* Imported service definitions do not have greater `stdver`. If the importing service definition has a `stdver`, every imported service definition must have one too
* All types are valid and follow the rules for each type and usage, including:
  * Only numeric primitives, pods, and named arrays may be arrays. Strings, varvalues, and structures may not be arrays
  * Enumerations may not be used in arrays
  * Pod fields must be numeric primitives, pods, or named arrays
  * Named array fields must be numeric primitives or named arrays, and all elements of a named array must have the same primitive type
  * Memory base types must be numeric primitives, pods, or named arrays
  * Objref types must be object types
  * Pods and named arrays must not be recursive
* Constant values must be within the range of their type, and constant structure fields must refer to constants defined in the same scope
* All implemented object types exist, and the implementing object exactly implements each member and constant of the implemented object. No implicit inheritance is assumed.
* All members and fields are valid
* The limits in [Limits](#limits) are not exceeded

## Verification

It shall be assumed that `RobotRaconteurGen --verify-robdef` accurately interprets the *Service Definition* standard.

The syntax of a *Service Definition* file can be checked against the grammar in this document with `python grammar/robdef_check.py FILE.robdef`. This checks syntax only, not the rules in [Service Definition Verification](#service-definition-verification).

## Conventions

Some conventions are recommended for *Service Definition* file formatting:

* Service names should use Java style package names, using reverse domain name order. All letters should be lowercase.
* Enumeration, structure, pod, namedarray, and object names should be nouns with each internal word capitalized (UpperCamelCase)
* All letters in constant names should be capitalized with internal words separated with underscores (ALL_CAPS)
* Field names, member names, parameter names, modifier names, and enumeration values should use lowercase for letters, and separate each internal word with underscores (snake_case)
* *Service Definition* scope declaration should not be indented. Fields, members, and enum values should be indented four spaces. Tabs should not be used for indentation.
* It is suggested that lines be split after 79 characters using the line continuation character `\`
* Line continuations should be indented four spaces more than the line before the continuation. Additional line continuations should match the indentation of the first continuation.
* Comments should match the indentation of the relevant declaration

These conventions are loosely based on Python PEP 8
