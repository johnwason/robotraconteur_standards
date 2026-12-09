<p align="center"><img src="../images/RRheader2.jpg"></p>

# Robot Raconteur JSON Encoding Standard

http://robotraconteur.com

http://github.com/robotraconteur

Copyright &copy; 2026 Wason Technology, LLC

*Robot Raconteur is a communication framework designed for use with robotics, automation, building control, and internet of things applications.*

## Abstract

Robot Raconteur values are normally carried in binary messages, as described in the [Robot Raconteur Value Types Standard](value_types.md). Many tools need the same values as text instead: command line clients, web applications, AI agents, log files, configuration files, and test fixtures. This standard specifies how Robot Raconteur values, messages, message entries, and message elements are encoded as JSON. The encoding is readable in its plain form, can be lossless where needed, and lets any value carry metadata. The file [robotraconteur.schema.json](robotraconteur.schema.json) is a JSON Schema (draft 2020-12) for documents in this encoding.

## Introduction

The encoding of a value is directed by its type. A JSON number `1` may be an `int32`, a `double`, or an enum, and a JSON object may be any structure. The type comes from the service definition: the root of a document states its type, and the type of every nested value follows from the declarations of fields and containers in service definitions. A reader therefore needs the service definitions for the types in a document. A document may carry them itself, so that it can be decoded with nothing else.

Each value is written in one of two forms:

* The *plain form*, such as `1.5`, `[1, 2, 3]`, or `{"x": 1, "y": 2}`. Most values in most documents are in plain form.
* An *envelope*, a JSON object whose property names all start with `$`. An envelope holds a value in plain form or as base64 bytes, and may state the type of the value and carry metadata.

Robot Raconteur names cannot start with `$`, so an envelope can never be mistaken for a structure. String map keys can start with `$`, so such keys are escaped (see [Maps](#maps)).

Messages, message entries, and message elements have their own form, which states the type of every element and so can be decoded without service definitions (see [Messages](#messages)).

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
| `$type` | Yes | The type of the value, as a [type string](#type-strings), or `$message`, `$messageentry`, or `$messageelement` |
| `$value` or `$b64value` | Yes, exactly one | The value. See [Envelopes](#envelopes) |
| `$robotraconteur-robdef` | No | Service definitions needed to decode the value |
| `$schema` | No, but writers should include it | The URI of a JSON Schema for the document. See [Version](#version) |
| Other names starting with `$` | No | Metadata. See [Metadata](#metadata) |

`$robotraconteur-robdef`, if present, is an array of strings. Each string is one service definition in the standard text format, as described in the [Robot Raconteur Service Definition Standard](service_defintion.md). Writers should include every service definition the document's types use, including imported ones, unless the reader is known to have them. If the reader already has a service definition with the same name, the embedded one takes precedence for decoding this document. `$robotraconteur-robdef` is only allowed at the root.

### Version

The schema for this standard is published at a URI that holds its version, `major.minor`:

```text
https://robotraconteur.com/schemas/json/<major>.<minor>/robotraconteur.schema.json
```

This document defines version 1.0, at `https://robotraconteur.com/schemas/json/1.0/robotraconteur.schema.json`. Writers should set `$schema` at the root to this URI and make it the first property, so that a Robot Raconteur JSON document can be recognized from the start of the text and its version is known.

A new minor version only adds things that a reader of an earlier minor version can ignore, such as new metadata. A new major version may change the encoding. If `$schema` is a URI under `https://robotraconteur.com/schemas/json/`, readers must reject the document if they do not support its major version, and should accept it if only the minor version is newer. A document may instead give the URI of another schema, such as one generated for its type, or no `$schema`; readers then assume the version they support.

## Envelopes

An envelope is a JSON object in which every property name starts with `$`. Any JSON object with at least one property name starting with `$` is an envelope, wherever it appears. An envelope must contain exactly one of:

* `$value`: the value in plain form.
* `$b64value`: the value as base64 bytes. See [Base64 Values](#base64-values).

It may also contain:

* `$type`: the type of the value. It is required at the document root and for `varvalue`. Elsewhere it is optional, and if present it must name the type declared in the service definition, with names fully qualified.
* Metadata.

An envelope must not directly hold another envelope: `$value` must not be an object with a property name starting with `$`. Envelopes may appear deeper inside `$value`, such as in list items or structure fields.

The following are equivalent ways to write a `double` field:

```json
"time": 1.5
"time": { "$value": 1.5 }
"time": { "$type": "double", "$value": 1.5, "$units": "s" }
"time": { "$b64value": "AAAAAAAA+D8=" }
```

### Metadata

Every property of an envelope other than `$type`, `$value`, and `$b64value` is metadata. Metadata may hold any JSON value. Readers must ignore metadata they do not recognize. Names starting with `$robotraconteur-` are reserved for this standard.

Metadata exists only in JSON. Robot Raconteur values have no metadata, so it is lost when a value is converted to a Robot Raconteur value, such as when it is passed to a function call.

## Type Strings

A type string is a Robot Raconteur type, written as in a service definition, with every named type fully qualified. For example:

```
double
uint8[]
double[3]
uint8[16-]
double[*]
double[2,3]
string{list}
com.robotraconteur.geometry.Pose
com.robotraconteur.geometry.Vector3[]
varvalue{string}
```

The rules are those of service definitions, with these additions:

* Named types must be fully qualified, since a type string has no service definition to resolve names in.
* The type must be concrete. `varvalue` alone, `void`, object types, and the `{generator}` container are not allowed. Containers of `varvalue`, such as `varvalue{list}`, are allowed.

Names starting with `$` are reserved for the types of this standard: `$message`, `$messageentry`, and `$messageelement`. They are not Robot Raconteur types.

## Plain Form

The plain form of each type is given below. Writers must write the canonical form given for each type. Readers must accept the canonical form, and may accept the alternatives stated.

### Floating Point Numbers

`double` and `single` are JSON numbers. Writers must write the shortest decimal that reads back to the same value: the same `double` for `double`, and the same `single` for `single`, so that `0.1` as a `single` is written `0.1`, not `0.10000000149011612`. Negative zero should be written `-0.0`.

JSON has no NaN or infinity, so these are written as the strings `"NaN"`, `"Infinity"`, and `"-Infinity"`. Other strings are not allowed.

Plain form does not keep the bits of a NaN, and some JSON libraries round numbers or lose negative zero. Where exact bits matter, use `$b64value`.

### Integers

`int8`, `uint8`, `int16`, `uint16`, `int32`, and `uint32` are JSON numbers, written as integers without a fraction or exponent. Readers must reject values outside the range of the type.

`int64` and `uint64` are decimal strings, such as `"-9223372036854775808"`, since many JSON libraries lose precision above 2<sup>53</sup>. The string must have no sign other than a leading `-` for `int64`, no leading zeros, and no spaces. Readers must reject values outside the range of the type.

### Booleans, Strings, and Complex Numbers

`bool` is `true` or `false`.

`string` is a JSON string.

`cdouble` and `csingle` are objects with both `real` and `imag`, each written as a floating point number of the matching precision:

```json
{ "real": 1.0, "imag": -0.5 }
```

### Arrays

An array of numbers, pods, or namedarrays is a JSON array of the plain form of its elements. A fixed length array must have exactly that length, and a maximum length array at most that length. Arrays must not be null.

```json
[1.0, 2.0, "NaN"]
```

### Multidimensional Arrays

A multidimensional array is an object with `dims` and `array`:

```json
{ "dims": [2, 3], "array": [1, 2, 3, 4, 5, 6] }
```

* `dims` is a non-empty array of `uint32`. The product of `dims` must not exceed 4294967295.
* `array` holds the elements flattened in column-major order (Fortran order), as in the [Value Types Standard](value_types.md). Its length must equal the product of `dims`.
* For a fixed size type, such as `double[2,3]`, `dims` must equal the declared dimensions.
* `array` may be an envelope with `$b64value` for numbers and namedarrays.

Multidimensional arrays must not be null.

### Structures

A structure is an object with one property for each field, named as in the service definition, holding the field's value. Writers must include every field. Property order is not significant. A structure may be null.

```json
{ "time": 1.5, "robot_position": [0.1, 0.2] }
```

### Pods

A pod is written as a structure is. Pods must not be null. A pod array is a JSON array of pod objects, and a pod multidimensional array has an `array` of pod objects.

Within a pod, fixed size multidimensional fields are written as multidimensional arrays, with `dims` equal to the declared dimensions, even though messages store them without dimensions.

### Named Arrays

A namedarray is an object with one property for each field, as a structure is. Fields that are namedarrays are nested objects, and fixed array fields are JSON arrays. Namedarrays must not be null.

```json
{ "orientation": { "w": 1, "x": 0, "y": 0, "z": 0 }, "position": { "x": 0.5, "y": 0, "z": 1.2 } }
```

A namedarray array is a JSON array of these objects. Since a namedarray is stored as numbers, a namedarray or namedarray array may also be written with `$b64value`, which holds the numbers of all elements in field order.

### Enums

Writers must write an enum as an object with its number and, if the number has a name in the definition, the name:

```json
{ "value": 2, "name": "jog" }
```

Readers must also accept the number alone, such as `2`, and the name alone, such as `"jog"`. If an object has both, readers must use the number.

### Lists

A list is a JSON array of its items, or null.

### Maps

A map is a JSON object, or null.

For a map with `int32` keys, each key is written as a decimal string, such as `"-5"`, with no leading zeros.

For a map with `string` keys, each key is written as the property name. A key whose first character is `$` or `%` is written with that character percent-encoded, as in service path indexes: `$` is written `%24` and `%` is written `%25`. Other keys are written unchanged. Readers decode the first three characters of any key that starts with `%`, and must reject a key that starts with `%` followed by anything other than `24` or `25`, or that starts with `$`.

| Key | Written |
| --- | --- |
| `serial` | `serial` |
| `$units` | `%24units` |
| `%rate` | `%25rate` |
| `a$b%c` | `a$b%c` |

This keeps the plain form of a map from being taken for an envelope.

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

## Base64 Values

`$b64value` holds a value as base64 (RFC 4648, with padding) of its bytes in Robot Raconteur message format:

* Elements are packed in order, little-endian.
* Floating point numbers are IEEE 754.
* Complex numbers are the real part followed by the imaginary part.
* `bool` is one byte, 0 or 1.
* A namedarray is its numbers in field order, and a namedarray array is the namedarrays in order.

`$b64value` is allowed for:

* Numbers, as scalars, arrays, and the `array` of multidimensional arrays. A scalar is one element, such as 8 bytes for a `double`.
* Namedarrays, as scalars, arrays, and the `array` of multidimensional arrays.
* The `Data` of numeric message elements.

It is not allowed for strings, structures, pods, enums, containers, or whole messages. The number of bytes must be a whole number of elements, and meet any fixed or maximum length of the type.

`$b64value` keeps the exact bits of every value, including NaN payloads, negative zero, and 64-bit integers, and is about a third larger than the binary data, much smaller than JSON numbers for large arrays.

```json
{ "$type": "double[]", "$b64value": "mpmZmZmZuT+amZmZmZnJPw==" }
```

## Messages

A message, message entry, or message element is held in an envelope whose `$type` is `$message`, `$messageentry`, or `$messageelement`, with the object in `$value`. These are allowed at the document root, and wherever an application documents that it stores them. They are not allowed in a `varvalue`, and `$b64value` is not allowed for them.

The form gives the logical content of messages, as described in the [Framework Architecture Standard](framework_architecture.md), [Message Version 2 Serialization Format](message_v2.md), and [Message Version 4 Serialization Format](message_v4.md). Sizes, counts, and the format version are not included, since serialization computes them, so messages of both versions are written in the same form. Property names are the field names of those standards.

### Message

```json
{
  "Header": {
    "SenderNodeID": "{6f1a3c2e-0b4d-4e8f-9a7c-1d2e3f4a5b6c}",
    "SenderNodeName": "reynard",
    "SenderEndpoint": 1,
    "ReceiverEndpoint": 2
  },
  "Entries": [ { ... } ]
}
```

| Header property | Type | Flag |
| --- | --- | --- |
| `MessageFlags` | `uint8` | See [Flags](#flags) |
| `SenderNodeID`, `ReceiverNodeID` | NodeID | ROUTING_INFO |
| `SenderNodeName`, `ReceiverNodeName` | string | ROUTING_INFO |
| `SenderEndpoint`, `ReceiverEndpoint` | `uint32` | ENDPOINT_INFO |
| `Priority` | `uint16` | PRIORITY |
| `MetaData` | string | META_INFO |
| `MessageID`, `MessageResID` | `uint16` | META_INFO |
| `StringTable` | array of `{ "Code": uint32, "Value": string }` | STRING_TABLE |
| `Extended` | base64 | EXTENDED |

A NodeID is a UUID string. Writers use the braced form, such as `{6f1a3c2e-0b4d-4e8f-9a7c-1d2e3f4a5b6c}`. Readers must also accept it without braces.

### Message Entry

| Property | Type | Flag |
| --- | --- | --- |
| `EntryFlags` | `uint8` | See [Flags](#flags) |
| `EntryType` | `uint16` | Always present. The number of the entry type |
| `ServicePath` | string | SERVICE_PATH_STR |
| `ServicePathCode` | `uint32` | SERVICE_PATH_CODE |
| `MemberName` | string | MEMBER_NAME_STR |
| `MemberNameCode` | `uint32` | MEMBER_NAME_CODE |
| `RequestID` | `uint32` | REQUEST_ID |
| `Error` | `uint16` | ERROR. The number of the error type |
| `MetaData` | string | META_INFO |
| `Extended` | base64 | EXTENDED |
| `Elements` | array of message elements | Always present |

### Message Element

| Property | Type | Flag |
| --- | --- | --- |
| `ElementFlags` | `uint8` | See [Flags](#flags) |
| `ElementName` | string | ELEMENT_NAME_STR |
| `ElementNameCode` | `uint32` | ELEMENT_NAME_CODE |
| `ElementNumber` | `int32` | ELEMENT_NUMBER |
| `ElementType` | number | Always present. The element type code |
| `ElementTypeName` | string | ELEMENT_TYPE_NAME_STR |
| `ElementTypeNameCode` | `uint32` | ELEMENT_TYPE_NAME_CODE |
| `MetaData` | string | META_INFO |
| `Extended` | base64 | EXTENDED |
| `Data` | See below | Always present |

An element has `ElementName` or `ElementNumber`, not both. `ElementType` must be a code that is sent in messages: 0 to 14, 101 to 103, 108 to 111, or 115 to 117. `Data` depends on `ElementType`:

| `ElementType` | `Data` |
| --- | --- |
| 0 (void) | `null` |
| 11 (string) | A JSON string |
| Numeric types | An array in the plain form of the type, even for a single number, or `{ "$b64value": ... }` |
| 101, 102, 103, 108, 109, 110, 111, 115, 116, 117 | An array of message elements |

```json
{
  "ElementName": "value", "ElementType": 101,
  "ElementTypeName": "experimental.reynard_the_robot.ReynardState",
  "Data": [
    { "ElementName": "time", "ElementType": 1, "Data": [1.5] },
    { "ElementName": "robot_position", "ElementType": 1, "Data": { "$b64value": "mpmZmZmZuT+amZmZmZnJPw==" } }
  ]
}
```

Readers must reject elements nested more than 512 deep.

### Flags

Each property in the tables above is present when its flag is set. A writer that stores a message exactly writes every property whose flag is set, even when its value is empty, and writes no others. The flags can then be derived from the properties present, and are written only when they differ from the derived flags:

* Element flags can always be derived.
* Entry flags can always be derived.
* Header flags can be derived, except UNRELIABLE (0x08), which has no property, and MULTIPLE_ENTRIES (0x40), which is derived as set when the number of entries is not one.

A reader serializing a message uses `MessageFlags`, `EntryFlags`, or `ElementFlags` if present, and otherwise the derived flags.

Writers may instead leave out empty strings, and an `Error` of 0, for readability. The message then has the same content, but its version 4 serialization may differ, and the derived flags may lack flags that version 2 serialization requires. A reader serializing such a message to version 2 must use the version 2 flags for every header, entry, and element that does not state its flags:

* Header: ROUTING_INFO, ENDPOINT_INFO, META_INFO, and MULTIPLE_ENTRIES.
* Entry: SERVICE_PATH_STR, MEMBER_NAME_STR, REQUEST_ID, ERROR, and META_INFO.
* Element: ELEMENT_NAME_STR, ELEMENT_TYPE_NAME_STR, and META_INFO, with ELEMENT_NUMBER in place of ELEMENT_NAME_STR for numbered elements.

## Readers and Writers

Writers must write canonical documents: the canonical plain form of each value, valid type strings, and escaped map keys. Writers may use envelopes, `$b64value`, and metadata anywhere they are allowed.

Readers must decode the value with the type given by the root `$type` and the service definitions, and must report an error, rather than guess, if a value does not match its type. In particular, readers must check the following, which JSON Schema cannot express:

* `int64` and `uint64` strings, and `int32` map keys, are within the range of their type.
* The length of a multidimensional `array` equals the product of `dims`.
* The byte count of a `$b64value` is a whole number of elements, and meets the length of the type.
* The value of a `varvalue` matches its `$type`.
* A `$type` outside the root and `varvalue` names the declared type.
* Message elements are nested at most 512 deep.

## JSON Schema

[robotraconteur.schema.json](robotraconteur.schema.json), with `$id` `https://robotraconteur.com/schemas/json/1.0/robotraconteur.schema.json`, validates the structure of a document: the root envelope, type strings, envelopes, and messages in full. Since a value's plain form depends on its type, it does not check that values match their types. Its `$defs` give a building block for each kind of value, such as `double`, `int64`, `multidimarray`, `enum`, `map_string`, and `varvalue`.

A schema for the values of a specific type can be generated from service definitions, using these building blocks. For a value of type T, it accepts the plain form of T, or an envelope whose `$value` is the plain form of T and whose `$type`, if present, is T.

## Design Notes

* **Maps as JSON objects.** Writing maps as arrays of `{ "$key": ..., "$value": ... }` entries would avoid escaping keys and keep `int32` keys as numbers. Objects were kept instead because they are much more readable, and work with common tools such as `jq` and JSON Pointer. Keys that need escaping are rare.
* **Varvalue envelopes.** Earlier tools wrote `varvalue` as `{ "type": ..., "value": ... }`. This standard uses the envelope form, `{ "$type": ..., "$value": ... }`, so that every typed value has the same form.

## Open Issues

* A packed layout for pods, so that pod arrays may use `$b64value`.
* A naming convention for metadata, so that tools do not use the same names for different things.
