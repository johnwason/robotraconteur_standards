<p align="center"><img src="../images/RRheader2.jpg"></p>

# Robot Raconteur JSON Message Profile

http://robotraconteur.com

http://github.com/robotraconteur

Copyright &copy; 2026 Wason Technology, LLC

*Robot Raconteur is a communication framework designed for use with robotics, automation, building control, and internet of things applications.*

## Abstract

The [Robot Raconteur JSON Encoding Standard](json_encoding.md) specifies how Robot Raconteur values are encoded as JSON. This profile extends it with forms for Robot Raconteur messages, message entries, and message elements, for debugging, packet captures, and tests. The profile is optional: implementations of the JSON encoding need not support it, and most applications, such as configuration files, logs, and tools that call services, only need values. The definitions for this profile are in the same JSON Schema, [robotraconteur.schema.json](robotraconteur.schema.json).

## Introduction

A message, message entry, or message element is held in an envelope whose `$type` is `$message`, `$messageentry`, or `$messageelement`, with the object in `$value`. These are allowed at the document root, and wherever an application documents that it stores them, in documents that otherwise follow the [JSON Encoding Standard](json_encoding.md). They are not allowed in a `varvalue`, and `$b64value` is not allowed for them.

The form gives the logical content of messages, as described in the [Framework Architecture Standard](framework_architecture.md), [Message Version 2 Serialization Format](message_v2.md), and [Message Version 4 Serialization Format](message_v4.md). Sizes, counts, and the format version are not included, since serialization computes them, so messages of both versions are written in the same form. Property names are the field names of those standards. Strings are JSON strings, which must be valid Unicode, so a captured message with a name, metadata, or string `Data` that is not valid UTF-8 cannot be written, and writers must report an error for it.

The objects of a message, which are the message, its header, entries, elements, and string table entries, have only the properties given below. Readers must reject any other property, including metadata, which is only allowed in envelopes. A property can therefore only be added to these objects in a new major version of the encoding.

A reader that does not implement this profile must reject a document whose root `$type` is `$message`, `$messageentry`, or `$messageelement`, with an error that says the profile is not supported.

Unlike values, message elements state their own types, so they can be decoded without service definitions.

The key words "must", "must not", "should", and "may" are used as in RFC 2119.

## Message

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

## Message Entry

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

## Message Element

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

An element has a name, as `ElementName` or `ElementNameCode`, or an `ElementNumber`, not both. A string and its code, such as `ElementName` and `ElementNameCode`, or `ServicePath` and `ServicePathCode` in an entry, may both be present: the serialization formats have a flag for each, so a message can carry both, and a captured message that does is stored as it is. The envelope with `$b64value` in `Data` may hold metadata, as any envelope may, but not `$value` or `$type`, since `ElementType` gives the type, and not `$schema` or `$robotraconteur-robdef`, which are only allowed at the document root, and its metadata follows the [rules for metadata names](json_encoding.md#metadata). `ElementType` must be a code that is sent in messages: 0 to 14, 101 to 103, 108 to 111, or 115 to 117. `Data` depends on `ElementType`:

| `ElementType` | `Data` |
| --- | --- |
| 0 (void) | `null` |
| 11 (string) | A JSON string |
| Numeric types | An array in the plain form of the type, even for a single number, or an envelope with `$b64value` |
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

Message elements are limited by the nesting limit of the [JSON Encoding Standard](json_encoding.md#limits): JSON objects and arrays nested at most 512 deep. Each element level takes two JSON levels, the element object and its `Data` array, so a message that nests elements more than about 250 deep cannot be written as JSON, though Robot Raconteur allows 512. Writers must report an error for such a message.

## Flags

Each property in the tables above is present when its flag is set. A writer that stores a message exactly writes every property whose flag is set, even when its value is empty, and writes no others. The flags can then be derived from the properties present, and are written only when they differ from the derived flags:

* Element flags can always be derived.
* Entry flags can always be derived.
* Header flags can be derived, except UNRELIABLE (0x08), which has no property, and MULTIPLE_ENTRIES (0x40), which is derived as set when the number of entries is not one.

A reader serializing a message uses `MessageFlags`, `EntryFlags`, or `ElementFlags` if present, and otherwise the derived flags.

When the flags are stated, the flag of every property present must be set, and readers must reject the message otherwise. MULTIPLE_ENTRIES is not checked against the number of entries. A flag may be set without its property: the field then has its default value, an empty string, zero, or an all-zero NodeID. Stated `ElementFlags` must not have ELEMENT_NUMBER together with ELEMENT_NAME_STR or ELEMENT_NAME_CODE.

Writers may instead leave out empty strings, and an `Error` of 0, for readability. The message then has the same content, but its version 4 serialization may differ, and the derived flags may lack flags that version 2 serialization requires. A reader serializing such a message to version 2 must use the version 2 flags for every header, entry, and element that does not state its flags:

* Header: ROUTING_INFO, ENDPOINT_INFO, META_INFO, and MULTIPLE_ENTRIES.
* Entry: SERVICE_PATH_STR, MEMBER_NAME_STR, REQUEST_ID, ERROR, and META_INFO.
* Element: ELEMENT_NAME_STR, ELEMENT_TYPE_NAME_STR, and META_INFO, with ELEMENT_NUMBER in place of ELEMENT_NAME_STR for numbered elements.

A reader that holds messages independently of the serialization version, as Robot Raconteur Core does, may combine the two: when flags are not stated, it uses the derived flags together with these version 2 flags, leaving out a `_STR` flag where only the matching `_CODE` property is present. The message can then be serialized as either version, since version 4 serialization recomputes the flags that depend on content, such as META_INFO and MULTIPLE_ENTRIES. A writer for such a reader states the flags only when they differ from the flags the reader would use, so that messages built by Robot Raconteur Core, which start with the version 2 flags, are written without flags.

## Readers

In addition to the checks of the [JSON Encoding Standard](json_encoding.md#readers-and-writers), readers of this profile must check that:

* `ElementType` is a code that is sent in messages.
* An element does not have `ElementNumber` together with `ElementName` or `ElementNameCode`, as properties or as stated `ElementFlags`.
* Stated `MessageFlags`, `EntryFlags`, and `ElementFlags` include the flag of every property present. JSON Schema cannot check this.
* `Data` matches `ElementType`.
* The objects of a message have no properties other than those of this profile.
