<p align="center"><img src="../images/RRheader2.jpg"></p>

# Robot Raconteur JSON Encoding Standard

http://robotraconteur.com

http://github.com/robotraconteur

Copyright &copy; 2026 Wason Technology, LLC

*Robot Raconteur is a communication framework designed for use with robotics, automation, building control, and internet of things applications.*

## Abstract

Robot Raconteur values are normally carried in binary messages, as described in the [Robot Raconteur Value Types Standard](value_types.md). Many tools need the same values as text instead: command line clients, web applications, AI agents, log files, configuration files, and test fixtures. This standard specifies how Robot Raconteur values are encoded as JSON. The optional [JSON Message Profile](json_messages.md) extends it to messages, message entries, and message elements. The encoding is readable in its plain form, can be lossless where needed, and lets any value carry metadata. The file [robotraconteur.schema.json](robotraconteur.schema.json) is a JSON Schema (draft 2020-12) for documents in this encoding.

## Introduction

The encoding of a value is directed by its type. A JSON number `1` may be an `int32`, a `double`, or an enum, and a JSON object may be any structure. The type comes from the service definition: the root of a document states its type, and the type of every nested value follows from the declarations of fields and containers in service definitions. A reader therefore needs the service definitions for the types in a document. A document may carry them itself, so that it can be decoded with nothing else.

Each value is written in one of two forms:

* The *plain form*, such as `1.5`, `[1, 2, 3]`, or `{"x": 1, "y": 2}`. Most values in most documents are in plain form.
* An *envelope*, a JSON object whose property names start with `$`. An envelope holds a value in plain form or as base64 bytes, and may state the type of the value and carry metadata.

Robot Raconteur names cannot start with `$`, so an envelope can never be mistaken for a structure. String map keys can start with `$`, so such keys are escaped (see [Maps](#maps)).

Messages, message entries, and message elements have their own form, defined by the optional [JSON Message Profile](json_messages.md).

The key words "must", "must not", "should", and "may" are used as in RFC 2119.

## Documents

A document is a JSON value whose root is an envelope with a `$type`. The value of the document is held in that envelope.

```json
{
  "$schema": "https://robotraconteur.com/schemas/json/1.0/robotraconteur.schema.json",
  "$robotraconteur-robdef": ["service experimental.reynard_the_robot\n\nstdver 0.10\n\nstruct ReynardState\n    field double time\n    field double[2] robot_position\nend\n"],
  "$type": "experimental.reynard_the_robot.ReynardState",
  "$value": { "time": 1.5, "robot_position": [0.1, 0.2] }
}
```

The root envelope may contain:

| Property | Required | Description |
| --- | --- | --- |
| `$type` | Yes | The type of the value, as a [type string](#type-strings), or a type of the [JSON Message Profile](json_messages.md) |
| `$value` or `$b64value` | Yes, exactly one | The value. See [Envelopes](#envelopes) |
| `$robotraconteur-robdef` | No | Service definitions needed to decode the value |
| `$schema` | No, but writers should include it | The URI of a JSON Schema for the document. See [Version](#version) |
| Other names starting with `$` | No | Metadata. See [Metadata](#metadata) |

`$robotraconteur-robdef`, if present, is an array of strings. Each string is one service definition in the standard text format, as described in the [Robot Raconteur Service Definition Standard](service_definition.md). Writers should include every service definition the document's types use, including imported ones, unless the reader is known to have them. If the reader already has a service definition with the same name, the embedded one must be identical to it: readers skip an identical embedded definition and reject a document whose embedded definition differs from the one they have. Two service definitions in `$robotraconteur-robdef` must not have the same name, and readers must reject a document in which they do.
`$schema` and `$robotraconteur-robdef` are only allowed at the root. Readers must reject an envelope anywhere else in the document that contains either.

### Version

The schema for this standard is published at a URI that holds its version, `major.minor`:

```text
https://robotraconteur.com/schemas/json/<major>.<minor>/robotraconteur.schema.json
```

This document defines version 1.0, at `https://robotraconteur.com/schemas/json/1.0/robotraconteur.schema.json`. Writers should set `$schema` at the root to this URI and make it the first property, so that a Robot Raconteur JSON document can be recognized from the start of the text and its version is known.

A new minor version is issued only to correct errors in the schema or in the text of this standard. It does not change the encoding and does not add features, so a document that is valid for one minor version is valid for every minor version of the same major version. Any new feature, including support for a new feature of Robot Raconteur, requires a new major version, which may change the encoding. The objects this standard defines with a fixed set of properties, which are complex numbers, multidimensional arrays, and the objects of the [JSON Message Profile](json_messages.md), are closed: readers reject any other property. Readers compare `$schema` as a string, without normalizing it as a URI. If it starts with exactly `https://robotraconteur.com/schemas/json/`, in lower case, the text that follows must be the major version, a `.`, the minor version, and a `/`, where each version is one or more decimal digits, such as `1.0/` or `1.12/`. Readers must reject the document if the text does not have this form or if they do not support its major version, and must accept it whatever its minor version, since minor versions do not change the encoding. Any other string, including one that differs only in the case of its letters or in its scheme, is the URI of another schema, such as one generated for the type of the document, and may be a relative reference. A document with no `$schema`, or with the URI of another schema, is a version 1 document: readers must read it as major version 1, and a later major version of this standard must not change that. A document of a later major version must therefore state its version in `$schema`. `$schema` must be a string.

## Envelopes

Any JSON object with at least one property name starting with `$` is an envelope, wherever it appears. Every property name of an envelope must start with `$`, so an object that mixes names with and without `$` is an error. An envelope must contain exactly one of:

* `$value`: the value in plain form.
* `$b64value`: the value as base64 bytes. See [Base64 Values](#base64-values).

It may also contain:

* `$type`: the type of the value. It is required at the document root and for `varvalue`. Elsewhere it is optional, and if present it must name the type declared in the service definition, with names fully qualified. Where the declared type is an array, the `$type` may state another length, so `double[]`, `double[5]`, and `double[5-]` are all allowed for a `double[]`: the value is decoded as an array of the declared type either way. The value must meet the declared type, and any length that the `$type` states.
* Metadata.

An envelope must not directly hold another envelope: `$value` must not be an object with a property name starting with `$`. Envelopes may appear deeper inside `$value`, such as in list items or structure fields.

A value may be written as an envelope where it is:

* The document root, which is always an envelope.
* A field of a structure, pod, or namedarray.
* An item of a list, or a value of a map.
* The `array` of a multidimensional array.
* A `varvalue`, which is always an envelope unless it is null.

The elements of an array are always in plain form, including the elements of pod and namedarray arrays: an element must not itself be an envelope. The fields of a pod or namedarray element may be envelopes, as the fields of any pod or namedarray may, such as `[{ "x": { "$value": 0, "$units": "m" }, "y": 0 }]`. Readers must reject an envelope in any other place.

The following are equivalent ways to write a `double` field:

```json
"time": 1.5
"time": { "$value": 1.5 }
"time": { "$type": "double", "$value": 1.5, "$units": "s" }
"time": { "$b64value": "AAAAAAAA+D8=" }
```

### Metadata

Every property of an envelope other than `$type`, `$value`, and `$b64value` is metadata, except `$schema` and `$robotraconteur-robdef`, which belong to the document root. Metadata may hold any JSON value. Readers must ignore metadata they do not recognize.

Two rules apply to metadata names:

* Names starting with `$robotraconteur-` are reserved for this standard and for extensions to it. Writers must not use a name with this prefix unless this standard or the specification of an extension defines it. Readers ignore the names they do not recognize, as they do any other metadata, so that a reader can read a document that uses an extension. The schema accepts any name with this prefix for the same reason, so it does not catch a misspelled `$robotraconteur-robdef`.
* Metadata must not be named `$ref`, `$id`, `$anchor`, `$defs`, `$dynamicRef`, `$dynamicAnchor`, `$recursiveRef`, `$recursiveAnchor`, or `$vocabulary`. These are keywords of JSON Schema that tools treat as references, identifiers, anchors, and definitions, and a tool may replace or move an object that has them. `$comment` is not reserved, since tools ignore it. Writers must not write them, and the schema rejects them. Readers ignore them, as they do any other metadata they do not recognize, and do not reject the document.

Metadata exists only in JSON. Robot Raconteur values have no metadata, so it is lost when a value is converted to a Robot Raconteur value, such as when it is passed to a function call.

## Type Strings

A type string is a Robot Raconteur type, written as in a service definition, with every named type fully qualified: a `VALUE_TYPE` of the grammar in the [Service Definition Standard](service_definition.md#type-syntax), whose named types are `QUALIFIED_NAME`s. For example:

```
double
uint8[]
double[3]
uint8[16-]
double[*]
double[2,3]
double[3,]
string{list}
com.robotraconteur.geometry.Pose
com.robotraconteur.geometry.Vector3[]
varvalue{string}
```

The rules are those of service definitions, with these additions:

* Named types must be fully qualified, since a type string has no service definition to resolve names in.
* The type must be concrete. `varvalue` alone, `void`, object types, and the `{generator}` container are not allowed. Containers of `varvalue`, such as `varvalue{list}`, are allowed.
* `string`, `varvalue`, structures, and enums cannot be arrays, and array lengths and dimensions are written without leading zeros, must be greater than zero, and must be at most 2147483647, so `double[0]` and `double[0-]` are not allowed. As in service definitions, a multidimensional array may have any number of fixed dimensions, and a trailing comma is written only for a single dimension: `double[3,]` is a multidimensional array with one dimension, and `double[2,3,]` is not allowed.

Names starting with `$` are reserved for types defined by this standard and its profiles, such as `$message`, `$messageentry`, and `$messageelement` of the [JSON Message Profile](json_messages.md). They are not Robot Raconteur types.

## Plain Form

The plain form of each type is given below. Writers must write the canonical form given for each type. Readers must accept the canonical form, and may accept the alternatives stated.

### Floating Point Numbers

`double` and `single` are JSON numbers. Writers must write a number that reads back to the same value: the same `double` for `double`, and the same `single` for `single`. It must have at most 17 significant digits for a `double` and 9 for a `single`, which are enough for every value. No other format is required: any legal JSON number may be used, with or without a fraction or an exponent, so `1`, `1.0`, and `1e0` are all allowed. Writers should write the shortest decimal that reads back to the same value, so that `0.1` as a `single` is written `0.1`, not `0.100000001`. Negative zero should be written `-0.0`.

Readers must accept any legal JSON number, with any number of digits, and must convert the decimal directly to the precision of the type, rounding to nearest. A `single` must not be read by converting to `double` and then to `single`: rounding twice gives a different `single` for some decimals, such as `1.000000059604644775390626`.

JSON has no NaN or infinity, so these are written as the strings `"NaN"`, `"Infinity"`, and `"-Infinity"`. Other strings are not allowed.

Readers must reject a number whose magnitude is too large for the type, such as `1e400` for a `double` or `1e39` for a `single`, and must not read it as infinity. A number too small for the type is not an error: it is read as the nearest subnormal or zero.

Plain form does not keep the bits of a NaN, and some JSON libraries round numbers or lose negative zero. Where exact bits matter, use `$b64value`.

### Integers

`int8`, `uint8`, `int16`, `uint16`, `int32`, and `uint32` are JSON numbers, written as integers without a fraction or exponent. Readers must reject a number written with a fraction or exponent, such as `1.0` or `1e3`, even when its value is an integer, and must reject values outside the range of the type. Zero is written `0`: readers must reject `-0`, since an integer has no negative zero. These rules also apply to `int64` and `uint64` written as JSON integers, to `dims`, to enum numbers, and to the numbers of the [JSON Message Profile](json_messages.md).

`int64` and `uint64` are decimal strings, such as `"-9223372036854775808"`, since many JSON libraries lose precision above 2<sup>53</sup>. The string must have no sign other than a leading `-` for `int64`, no leading zeros, and no spaces, and zero is `"0"`, not `"-0"`. Readers must reject values outside the range of the type.

So that hand-written documents, such as configuration files, can use plain numbers, readers must also accept an `int64` or `uint64` written as a JSON integer from -(2<sup>53</sup>-1) to 2<sup>53</sup>-1, within the range of the type, and must reject larger magnitudes written this way. Writers must write strings.

### Booleans, Strings, and Complex Numbers

`bool` is `true` or `false`.

`string` is a JSON string. Robot Raconteur strings are UTF-8, so a string must be valid Unicode: readers must reject a string or property name with an unpaired surrogate escape, such as `"\ud800"`, and writers must report an error for a string that is not valid UTF-8 rather than replace characters.

`cdouble` and `csingle` are objects with exactly `real` and `imag`, each written as a floating point number of the matching precision:

```json
{ "real": 1.0, "imag": -0.5 }
```

### Arrays

An array of numbers, pods, or namedarrays is a JSON array of the plain form of its elements. A fixed length array must have exactly that length, and a maximum length array at most that length. Arrays must not be null.

```json
[1.0, 2.0, "NaN"]
```

### Multidimensional Arrays

A multidimensional array is an object with exactly `dims` and `array`:

```json
{ "dims": [2, 3], "array": [1, 2, 3, 4, 5, 6] }
```

* `dims` is a non-empty array of `uint32`. The product of `dims` must not exceed 4294967295.
* `array` holds the elements flattened in column-major order (Fortran order), as in the [Value Types Standard](value_types.md). Its length must equal the product of `dims`.
* For a fixed size type, such as `double[2,3]`, `dims` must equal the declared dimensions.
* `array` may be an envelope, such as one with `$b64value` for numbers and namedarrays. If the envelope has a `$type`, it must be the element type as a variable length array, such as `double[]`, whatever the dimensions.

Multidimensional arrays must not be null.

### Structures

A structure is an object with one property for each field, named as in the service definition, holding the field's value. Writers must include every field. Property order is not significant. A structure may be null.

Readers must reject a structure with a missing field. Readers must ignore a property that is not a field of the structure, so that a document written with a newer version of a service definition, which adds fields, can still be read. Readers ignore the value of such a property whatever it holds, and need not check it against the rules for envelopes: only the type of the field, which the reader does not have, says where an envelope is allowed in it. Writers must still write a valid value. Such a property must still have a valid field name: a `NAME` of the [Service Definition Standard](service_definition.md#names), which is an identifier that is not a keyword and is not reserved, so `end`, `double`, `this`, `rrvalue`, `RobotRaconteurX`, and `get_x` are not allowed. These rules apply to pods and namedarrays too.

```json
{ "time": 1.5, "robot_position": [0.1, 0.2] }
```

### Pods

A pod is written as a structure is. Pods must not be null. A pod array is a JSON array of pod objects, and a pod multidimensional array has an `array` of pod objects.

Within a pod, fixed size multidimensional fields are written as multidimensional arrays, with `dims` equal to the declared dimensions, even though messages store them without dimensions. Since the dimensions are fixed, readers must also accept the flattened array alone, in column-major order, or an envelope holding it, such as `[1, 0, 0, 1]` or `{ "$b64value": "..." }` for a `double[2,2]` field. An envelope holding the flattened array may state the `$type` of the field, such as `double[2,2]`. Fields of namedarrays cannot be multidimensional.

### Named Arrays

A namedarray is an object with one property for each field, as a structure is. Fields that are namedarrays are nested objects, and fixed array fields are JSON arrays. Namedarrays must not be null.

```json
{ "orientation": { "w": 1, "x": 0, "y": 0, "z": 0 }, "position": { "x": 0.5, "y": 0, "z": 1.2 } }
```

A namedarray array is a JSON array of these objects. Since a namedarray is stored as numbers, a namedarray or namedarray array may also be written with `$b64value`, which holds the numbers of all elements in field order.

### Enums

An enum is an `int32`, and is written as its number, as an integer:

```json
2
```

Names of enum values are not written. Readers must accept only the number, and must reject a name, such as `"jog"`, or any other form. A number that has no name in the definition is not an error.

### Lists

A list is a JSON array of its items, or null.

### Maps

A map is a JSON object, or null.

For a map with `int32` keys, each key is written as a decimal string, such as `"-5"`, with no leading zeros, and zero is `"0"`, not `"-0"`.

For a map with `string` keys, each key is written as the property name. A key whose first character is `$` or `%` is written with that character percent-encoded, as in service path indexes: `$` is written `%24` and `%` is written `%25`. Other keys are written unchanged. Readers decode the first three characters of any key that starts with `%`, and must reject a key that starts with `%` followed by anything other than `24` or `25`, or that starts with `$`.

| Key | Written |
| --- | --- |
| `serial` | `serial` |
| `$units` | `%24units` |
| `%rate` | `%25rate` |
| `a$b%c` | `a$b%c` |

This keeps the plain form of a map from being taken for an envelope. A key is not a name, so it may be any string, including a keyword such as `end`.

### varvalue

A `varvalue` is null, or an envelope with `$type` giving the concrete type of its value:

```json
{ "$type": "double[]", "$value": [1.0, 2.0] }
{ "$type": "com.robotraconteur.geometry.Pose", "$value": { ... } }
```

The type must be a [type string](#type-strings), not one of the `$` types of this standard. Metadata may be added to the same envelope.

Messages do not keep all the information of a type, so a value that passes through a message comes back with the type the receiver reads. Writers should use these types, which are what a value read from a message has:

| Value | `$type` |
| --- | --- |
| Numbers, including a single number | `T[]`, such as `double[]` |
| Numeric multidimensional array | `T[*]` |
| String | `string` |
| Structure | The structure type |
| Pod or namedarray, or arrays of them | `T[]` |
| Pod or namedarray multidimensional array | `T[*]` |
| List | `varvalue{list}` |
| Map | `varvalue{int32}` or `varvalue{string}` |

An enum in a `varvalue` is sent as `int32` and is read as `int32[]`. Readers must accept any concrete type, such as `double` or `double[3]`.

A `varvalue` written with another type, such as `double`, comes back with the type in the table, such as `double[]`, once it passes through a message or a language binding. Tools that compare documents should therefore compare them after converting each `varvalue` to the type in the table.

## Base64 Values

`$b64value` holds a value as base64 (RFC 4648, with padding) of its bytes in Robot Raconteur message format:

* Elements are packed in order, little-endian.
* Floating point numbers are IEEE 754.
* Complex numbers are the real part followed by the imaginary part.
* `bool` is one byte. Writers must write 0 for false and 1 for true. Readers must read 0 as false and any other byte as true.
* A namedarray is its numbers in field order, and a namedarray array is the namedarrays in order.

`$b64value` is allowed for:

* Numbers, as scalars, arrays, and the `array` of multidimensional arrays. A scalar is one element, such as 8 bytes for a `double`.
* Namedarrays, as scalars, arrays, and the `array` of multidimensional arrays.
* The `Data` of numeric message elements, in the [JSON Message Profile](json_messages.md).

It is not allowed for strings, structures, pods, enums, containers, the fields inside a namedarray, or whole messages. It is not allowed for a multidimensional array as a whole either, since the bytes do not hold the dimensions: the array is written with `$value`, which holds `dims`, and its `array` may use `$b64value`. The one exception is a fixed size multidimensional field of a [pod](#pods), whose dimensions are declared. Numeric fields of pods are numbers, and may use it. The number of bytes must be a whole number of elements, and meet any fixed or maximum length of the type.

The base64 must be strict: only the characters of the standard alphabet, with no whitespace, padded with `=` to a multiple of 4 characters, and with the unused bits of the last character zero. Readers must reject anything else.

`$b64value` keeps the exact bits of every value, including NaN payloads, negative zero, and 64-bit integers, and is about a third larger than the binary data, much smaller than JSON numbers for large arrays.

```json
{ "$type": "double[]", "$b64value": "mpmZmZmZuT+amZmZmZnJPw==" }
```

## Limits

These rules apply to the JSON text of every document:

* JSON objects and arrays must not be nested more than 512 deep, counting the root object as 1. Readers must reject deeper documents with an error, and should check the depth while parsing, so that deep input cannot exhaust the stack of a recursive parser. Robot Raconteur values in real use are far shallower.
* Property names within an object must be unique. Writers must not write duplicate names, and readers should reject them. JSON libraries differ in which duplicate they keep.
* Readers may limit the size of a document, the length of strings, and the number of elements of arrays, maps, and lists, to protect against hostile input. A reader must report an error when a limit is exceeded, never truncate the value.

## Readers and Writers

Writers must write canonical documents: the canonical plain form of each value, valid type strings, and escaped map keys. Writers may use envelopes, `$b64value`, and metadata anywhere they are allowed.

Readers must decode the value with the type given by the root `$type` and the service definitions, and must report an error, rather than guess, if a value does not match its type. In particular, readers must check the following, which JSON Schema cannot express:

* `int64` and `uint64` strings, and `int32` map keys, are within the range of their type.
* Integers are written without a fraction or exponent, and zero is not written `-0`. JSON Schema treats `1.0` and `-0` as the integers 1 and 0.
* Floating point numbers are not too large for their type. The schema checks this for `single`, except for decimals so close to the limit that a validator reads them as the same `double` as a valid `single`, and a validator cannot see a `double` that is out of range.
* The length of a multidimensional `array` equals the product of `dims`.
* A `$b64value` is strict base64: its length is a multiple of 4, its padding is correct, and its unused bits are zero. The schema checks only its characters, so that validators can handle very large values.
* The byte count of a `$b64value` is a whole number of elements, and meets the length of the type.
* The value of a `varvalue` matches its `$type`.
* A `$type` outside the root and `varvalue` names the declared type, and the value meets any length that the `$type` of an array states.
* An envelope appears only where one is allowed, and not as an element of an array. The schema checks the form of every envelope, but only a schema generated for the type knows where one is allowed.
* A structure, pod, or namedarray has every field, and its other property names are valid field names.
* Strings and property names have no unpaired surrogates.
* JSON is nested at most 512 deep, and property names are unique.

## JSON Schema

[robotraconteur.schema.json](robotraconteur.schema.json), with `$id` `https://robotraconteur.com/schemas/json/1.0/robotraconteur.schema.json`, validates the structure of a document: the root envelope, type strings, envelopes, and the messages of the [JSON Message Profile](json_messages.md) in full, apart from their flags: it does not check that stated flags agree with the properties present, or with each other. It checks every envelope in the document, at any depth: since no plain form has a property name starting with `$`, any object with such a name is checked as an envelope, with only `$` names, exactly one of `$value` and `$b64value`, a valid `$type`, no metadata with a reserved name such as `$ref` or `$id`, and no `$schema` or `$robotraconteur-robdef` below the root. Metadata is not searched, since it may hold any JSON value. The schema cannot tell a property that is not a field from one that is, so it also checks the envelopes inside the properties that a reader ignores, and is stricter than a reader there. At the root and in every `varvalue`, which always state a `$type`, it checks `$value` against the type as far as the name of the type allows: strings, numbers, arrays and multidimensional arrays of numbers are checked in full, apart from array lengths and dimensions and including an `array` that is an envelope, and a list or map is checked to be an array or an object with valid keys. The items of a list or map of strings, numbers, or arrays of numbers are checked in the same way, including items that are envelopes, and the items of a list or map of `varvalue` are checked as `varvalue`s. Values of named types, and the items of lists and maps of named types, depend on service definitions, so it does not check them. Its patterns use only regular expression features that common engines share, with no lookahead, with ASCII character classes written out instead of `\w` and `\s`, which match Unicode characters in some engines, and with nothing inside a character class that the `v` flag of ECMAScript would need escaped. Each string that a pattern anchors at its end is also checked not to end with a line terminator, which is a line feed, carriage return, U+0085, U+2028, or U+2029, since some engines let `$` match before one. The schema uses no `format`, and states `type` wherever a keyword applies to only one type, so that validators with a strict mode, such as Ajv, accept it. Where an envelope states a `$type` that is a string or a container, it rejects `$b64value`, and it does the same at the root and in a `varvalue` for a `$type` that is a multidimensional array. It rejects a keyword or a reserved name as the name of a field.

Validating a document against the schema takes much more stack than reading it. Common JSON Schema validators recurse several times for each level of the document, and on some documents within the [nesting limit](#limits) of 512 they run out of stack and fail with an error instead of giving a result. With their default settings, python-jsonschema fails on about 45 nested `varvalue{list}` levels, about 90 levels of JSON, and on about 60 nested message elements, and Ajv fails on about 40 nested `varvalue{list}` levels. The time to validate also grows faster than the depth, since each `varvalue` is checked both as a value of its type and as an envelope. A tool that validates documents from untrusted sources against the schema should check the depth of the document first, in a pass that does not recurse, such as while parsing, and should not give the validator a document deeper than the validator can handle. Such a document is not invalid: a reader must still read it if it is within the nesting limit. The tests of the schema check that python-jsonschema and Ajv, with their default settings, can validate 32 nested `varvalue{list}` levels and 32 nested message elements.

### Generated Schemas

A schema for the documents of a specific type can be generated from service definitions. Unlike the schema of this standard, it checks every value against its declared type, and each `varvalue` against the named types of the service definitions it was generated from. It refers to these definitions in the `$defs` of the schema, which are kept for every version with the same major version:

| Definition | Use |
| --- | --- |
| `double`, `single`, `int8` to `uint64`, `bool`, `string`, `cdouble`, `csingle` | The plain form of a primitive |
| `array` | An array. The generated schema adds `items`, and `minItems` and `maxItems` for a fixed or maximum length |
| `multidimarray` | A multidimensional array. The generated schema adds the form of `array`, and a `const` for `dims` when they are fixed |
| `structure`, `pod`, `namedarray` | An object of fields. The generated schema adds `properties` and `required`. `structure` accepts null, and `pod` and `namedarray` do not |
| `enumValue` | An enum, as its number |
| `list`, `mapInt32`, `mapString` | A container. The generated schema adds `items` or `additionalProperties`, in an `anyOf` with `null` |
| `varvalue` | A `varvalue`. The generated schema may add a check of `$value` for each `$type` that is a named type |
| `envelope` | An envelope anywhere other than the root |
| `valueEnvelope` | An `envelope` that must hold `$value`, for types that have no base64 form |

The other definitions, including `envelopeCommon`, `nestedEnvelopes`, `typedValue`, and those of the [JSON Message Profile](json_messages.md), are parts of the schema itself, and may change in a minor version.

Keeping a definition means that its name and what it stands for do not change. The schema checks less than this standard requires, and some of the definitions in the table are built from the others, so what a definition accepts may still change in a minor version, which corrects errors, in one direction only: it may become stricter to enforce a rule that this standard already states for version 1.0, such as an array length that the schema does not check today. A document that such a change rejects was never valid. A minor version must not make a definition reject a document that is valid by this standard, and must not use the schema to add a rule that the standard does not state.

A generated schema is built by these rules:

* The schema of the document refers to the schema of this standard as a whole, and adds a `const` for `$type` and the plain form of the type for `$value`.
* Where a value of type T may be an [envelope](#envelopes), the schema accepts the plain form of T, or an `envelope` whose `$value` is the plain form of T and whose `$type`, if present, is T, or for an array, T with any length. It uses `valueEnvelope` where T has no [base64 form](#base64-values).
* The elements of an array are the plain form of the element type alone.
* A `varvalue` is the `varvalue` of the schema, which checks values of primitive types. The generated schema adds rules for each named type of the service definition of the document's type and of those it imports, directly or through another import, or of every service definition given when the document's type has no named type, such as `varvalue{list}`. When `$type` is the type, an array or multidimensional array of it, or a list or map of any of these, `$value` is checked to be the plain form, apart from array lengths and dimensions, and `$b64value` is allowed only for a namedarray or an array of one. A `$type` that is an array of a structure or enum is rejected. The items of a list or map of `varvalue` are checked in the same way. A `varvalue` whose type is from any other service definition, or is a name that the service definition does not define, such as a type that a newer version of it adds, is accepted and checked only as the schema of this standard checks it. JSON Schema has no warnings, so a tool that validates with a generated schema should itself warn of each `varvalue` whose type the schema was not generated for, since its value has not been checked. A reader that does not have the definition of the type cannot decode the value, and must report an error. A generated schema may instead be strict, and reject a `$type` that is a name its service definitions do not define; a strict schema catches a misspelled type name, but rejects documents written with a newer version of a service definition that adds types. The lenient form is the default.
* Each schema object that adds a keyword for one JSON type, such as `properties`, `items`, or `pattern`, also states that `type`, as the schema of this standard does, so that validators with a strict mode, such as Ajv, accept the generated schema. Since a list or map may be null, its `items` or `additionalProperties` go in an `anyOf` with `{"type": "null"}`.
* The `array` of a multidimensional array is an array of the plain form of the element type, or an `envelope` holding one whose `$type`, if present, is the element type as a variable length array.
* A fixed size multidimensional field of a pod also accepts the flattened array, and an `envelope` holding it, which may use base64 and may state the `$type` of the field.

[robdef_schema.py](../schema/robdef_schema.py) is a reference implementation of these rules. It writes the schema for the documents of a type, given the service definitions the type uses, and writes the strict form with `--unknown-types reject`. [experimental.json_example.Reading.schema.json](../schema/tests/generated/experimental.json_example.Reading.schema.json) is the schema it writes for the structure `Reading` of [experimental.json_example.robdef](../schema/tests/generated/experimental.json_example.robdef), with a document and cases that it accepts and rejects. The directory [schema/tests](../schema/tests) holds cases for the schema of this standard, as JSON files that any implementation can use.

## Design Notes

* **Maps as JSON objects.** Writing maps as arrays of `{ "$key": ..., "$value": ... }` entries would avoid escaping keys and keep `int32` keys as numbers. Objects were kept instead because they are much more readable, and work with common tools such as `jq` and JSON Pointer. Keys that need escaping are rare.
* **Messages as a profile.** Every binding needs values, for configuration, logs, and fixtures. JSON messages are mostly for debugging and packet captures, and need flag and header rules that value readers do not, so they are an optional profile rather than part of this standard.
* **Unknown fields are ignored.** Rejecting them would break every older reader whenever a service definition gains a field. Since every field is required, a misspelled field name is still caught as a missing field.
* **The nesting limit.** 512 levels is a security limit for parsers, not a size that values are expected to reach: real values nest a few dozen levels at most. JSON Schema validators that recurse may fail on documents far shallower than the limit, as described under [JSON Schema](#json-schema).
* **Enums as numbers.** An enum is an `int32` in messages, and is written as that number. A name would be easier to read, but a document would then depend on the names of the definition it was written with: renaming a value, or reading with an older definition that lacks it, would make the document fail to decode. Accepting names only on reading was considered and left out, so that there is one form and every reader decodes the same documents.
* **Reserved metadata names.** Most metadata names are left to applications, but the JSON Schema keywords for references, identifiers, anchors, and definitions, such as `$ref`, `$id`, and `$defs`, are not allowed, since tools that resolve JSON references would act on them. Names starting with `$robotraconteur-` are kept for this standard and its extensions. The schema accepts all of them, at the cost of not catching a misspelled name, so that extensions can add names without making documents fail the schema.
* **Varvalue envelopes.** Earlier tools wrote `varvalue` as `{ "type": ..., "value": ... }`. This standard uses the envelope form, `{ "$type": ..., "$value": ... }`, so that every typed value has the same form.

## Open Issues

* A packed layout for pods, so that pod arrays may use `$b64value`.
* A naming convention for metadata, so that tools do not use the same names for different things. Only `$robotraconteur-` and the JSON Schema keywords listed under [Metadata](#metadata) are reserved so far.
