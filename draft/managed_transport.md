<p align="center"><img src="../images/RRheader2.jpg"></p>

# Robot Raconteur Managed Transport Standard

http://robotraconteur.com

http://github.com/robotraconteur

Copyright &copy; 2026 Wason Technology, LLC

*Robot Raconteur is a communication framework designed for use with robotics, automation, building control, and internet of things applications.*

Draft: control protocol V1, preface V1.

This is the cross-language contract between a **member** (a node running a ManagedTransport instance) and a **broker**. All implementations (C++, Rust, TypeScript, brokers) must follow this document.

Implementations:
- C++ member: `RobotRaconteur::ManagedTransport` in RobotRaconteurCore (reference member).
- Rust broker: `robotraconteur-managed-broker` library and the `robotraconteur-managed-broker` executable (reference broker).
- Python broker: `robotraconteur-managed-broker-py` (standard library only).
- Rust member: `robotraconteur-managed` (to become `transport/managed.rs` in the `robotraconteur` crate).

Key words MUST, SHOULD and MAY are used as in RFC 2119.

## 1. Overview

A member connects to a broker over a **control link**. The broker arranges each Robot Raconteur connection to or from the member as a separate **data stream**, in one of three modes:

- `direct`: the target member opens a one-shot listener and the requester connects to it. The broker is not on the data path.
- `relay`: both ends connect to the broker's data address and the broker pipes the bytes.
- `fd`: both ends connect to the broker's data address and the broker passes the requester's socket to the target with `SCM_RIGHTS`, then leaves the data path (POSIX only, optional).

A data stream starts with a **preface** that carries a ticket. After a successful preface, it is an ordinary Robot Raconteur stream transport connection: the dialing side of the *Robot Raconteur* connection sends `CreateConnection` as for LocalTransport.

All sockets are AF_UNIX stream sockets. On Windows, AF_UNIX is used as by LocalTransport.

## 2. Control link

### 2.1 Connection

The member connects to the broker AF_UNIX socket path, or uses a connected socket it inherited from the broker (see §6).

The broker MUST authenticate the member before accepting the handshake:
- a member on an inherited socket is trusted;
- a member that connected by path MUST present the token, if the broker requires one, and SHOULD pass a peer credential check (`SO_PEERCRED` on Linux, `getpeereid` on BSD/macOS). The default policy is same user plus token. Windows has no peer credential check here: there the default policy is the token, with the sockets in a directory whose ACL admits only the broker's user.

### 2.2 Framing

The control link uses Robot Raconteur stream framing with **message format version 2** (`RRAC` magic). Message version 4 and string tables are not negotiated on the control link. Heartbeats (`ConnectionTest` / `ConnectionTestRet` entries) work as on any stream transport. Both sides MUST answer `ConnectionTest`. The reference member sends a heartbeat after 5 s of inactivity and closes the link after 30 s without receiving anything.

A control message MUST NOT exceed 12 MiB, and a receiver MUST accept messages up to that size. `GetLocalNodeServices` responses can be large. The handshake (§2.3) is the exception, because the broker reads the request before it has authenticated the member: the `ManagedConnect` request and response MUST NOT exceed 64 KiB each, and a receiver MAY refuse larger messages until the handshake is complete.

There is no `CreateConnection` on the control link. The first message is the `ManagedConnect` handshake.

### 2.3 Handshake: StreamOp `ManagedConnect`

The member sends a message with a single `StreamOp` entry, `MemberName = "ManagedConnect"`. The header `SenderNodeID` and `SenderNodeName` hold the member's identity if it has one, otherwise the any-NodeID and an empty name.

Request elements:

| Element | Type | Required | Meaning |
|---|---|---|---|
| `capabilities` | `uint32[]` | yes | Paged capability codes (§2.4): supported control versions and member features |
| `schemes` | `string{list}` | yes | Requested URL schemes, e.g. `rr+workers` |
| `role` | `string` | yes | `client`, `server` or `client,server` |
| `token` | `string` | no | Authentication token |
| `nodeid` | `string` | no | Requested NodeID |
| `nodename` | `string` | no | Requested NodeName |
| `pid` | `uint32` | no | Member process id, informational |

The broker answers with a `StreamOpRet` entry, `MemberName = "ManagedConnect"`. On failure, `Error` is set with the usual `errorname` and `errorstring` elements (for example `RobotRaconteur.AuthenticationError` for a wrong token) and the broker closes the link. On success, the header `SenderNodeID` is the broker's NodeID and the elements are:

| Element | Type | Required | Meaning |
|---|---|---|---|
| `capabilities` | `uint32[]` | yes | Negotiated capability codes (§2.4) |
| `schemes` | `string{list}` | yes | Accepted schemes. MUST be a subset of the requested schemes |
| `nodeid` | `string` | no | Assigned NodeID |
| `nodename` | `string` | no | Assigned NodeName |
| `data_address` | `string` | no | Broker data socket for `relay` mode. MUST be an absolute path |
| `listen_dir` | `string` | no | Broker-private directory for `direct` mode listeners. MUST be an absolute path |
| `flags` | `string{list}` | yes | Zero or more of `exclusive`, `close_direct_on_broker_loss` |
| `session` | `string` | no | Broker session id: a random value of at least 128 bits, hex encoded, new each time the broker starts. Scopes `connection_id` values (§2.6) |

Identity: a member applies the assigned `nodeid` and `nodename` only if it does not already have them, because a node may belong to several brokers. A broker MUST accept that a member keeps its own identity. The reference broker returns `nodeid` and `nodename` whenever the request header lacked them: either the identity requested in the `nodeid`/`nodename` elements or one it assigned.

A node can gain an identity while the handshake is in progress, for example from another broker. If the response assigns a `nodeid` or `nodename` and the node by then has a different one, the broker has registered the wrong identity. The member MUST close the control link and repeat the handshake with its actual identity in the header. The broker may not yet have removed the first registration, so the member SHOULD wait briefly and retry if the repeated handshake fails with `NodeIDAlreadyInUse` or `NodeNameAlreadyInUse`. A member on an inherited socket cannot do this, so it MUST fail the start with an error.

A node whose NodeName was deliberately set to empty looks to the broker like a node without one, and repeating the handshake would not change that. If the response assigns a `nodename` to such a node, the member keeps its empty name and continues with the link. It SHOULD log a warning.

A broker MUST refuse a member whose NodeID, or non-empty NodeName, is already registered by another member of the same broker (`RobotRaconteur.NodeIDAlreadyInUse` / `RobotRaconteur.NodeNameAlreadyInUse`). Attestation relies on this uniqueness. The broker's own NodeID counts as registered: a broker MUST refuse it with `NodeIDAlreadyInUse` except for the broker identity member (§4.1).

Flags:
- `exclusive`: the broker requests that the member not publish itself through other transports (LocalTransport server, TCP server, discovery announce). Members expose this as `IsExclusiveRequested()`; languages with NodeSetup support MAY honour it automatically.
- `close_direct_on_broker_loss`: when the control link drops, the member closes every data stream arranged by this broker, including `direct` ones. Without the flag, `direct` streams survive broker loss. `relay` mode streams end with the broker anyway.

### 2.4 Capability negotiation

The handshake negotiates the control protocol version and member features with paged capability codes, as `CreateConnection` does for the message format (`TransportCapabilityCode_*`). Each `uint32` is a **page** in the top 12 bits (mask `0xFFF00000`) ORed with feature **bits** in the low 20 bits. A sender lists each page at most once; a receiver ORs the bits of repeated pages.

| Page | Code | Bits |
|---|---|---|
| Control | `0x10000000` | `0x00000001` V1 |
| Member | `0x10100000` | `0x00000001` `can_listen`: the member can open `direct` mode listeners; `0x00000002` `fdpass`: the member supports `fd` mode (§3.4) as requester and as target |

Pages `0x10200000`–`0x10F00000` are reserved for this protocol. The page codes do not overlap the `CreateConnection` pages, although the two are never sent on the same link.

Rules:
- The member MUST send the Control page with a bit set for every control protocol version it supports, and the Member page with its features. It MAY omit a page with no bits set, except the Control page.
- The broker selects the **highest** version bit set in both its own and the member's Control page. If there is none, or the Control page is missing, it refuses the member with `RobotRaconteur.ProtocolError`.
- The broker answers with the Control page with **exactly one** bit set, the selected version, and the Member page with the bits it recognises from the request. Other pages it does not recognise are left out of the answer and otherwise ignored.
- The member MUST refuse an answer whose Control page is missing, has more or fewer than one bit set, or selects a version it did not offer.
- The rest of the control link follows the selected version. Version 1 is described in this document.

The broker's `flags` are settings it chooses, not capabilities, so they stay a `string{list}`.

### 2.5 Requests

After the handshake, both sides send requests and responses as messages with a single entry:

- `ServicePath = "ManagedNodeControl"`;
- requests have `EntryType = FunctionCallReq`, responses `FunctionCallRes`;
- `MemberName` is the operation name;
- `RequestID` is the request id, chosen by the requester and echoed in the response;
- errors use the entry `Error` field with `errorname` and `errorstring` elements;
- an unknown operation is answered with `MessageErrorType_MemberNotFound` (`RobotRaconteur.MemberNotFound`).

Messages with any other service path are ignored. A message with more than one entry is a protocol error, and the receiver MUST close the link.

Requests in both directions are independent, and responses can arrive in any order. Each side MUST keep receiving and answering requests while its own requests are outstanding. Otherwise two members that connect to each other at the same time would wait for each other until a timeout.

Element types: `string` is `char[]`. `string{list}` and `string{string}` use the standard Robot Raconteur list and map packing.

NodeIDs in elements (`nodeid`, `peer_nodeid`, `nodeids`) are strings in the form `{xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx}`. In URLs they are written without braces. Receivers MUST accept both forms in both places, and MUST compare NodeIDs by value, not as strings.

#### Member → broker

**`RequestTransportConnection`**: open a data stream to `url`.

| Request | Type | |
|---|---|---|
| `url` | `string` | The full connection URL, e.g. `rr+workers:///?nodename=w1&service=svc` |
| `prefer` | `string` | Optional. `relay` asks for relay mode (fallback after a failed `direct` attempt) |

| Response | Type | |
|---|---|---|
| `mode` | `string` | `direct`, `relay` or `fd` |
| `address` | `string` | Socket path to dial |
| `ticket` | `string` | Hex-encoded ticket, 16–64 bytes |
| `connection_id` | `uint64` | Broker id for revocation |
| `peer_nodeid` | `string` | Optional. Attested NodeID of the target |
| `peer_nodename` | `string` | Optional |
| `peer_username` | `string` | Optional |
| `verified` | `uint32` | `1` if the broker attests the peer identity |
| `attrs` | `string{string}` | Optional broker attributes (principal, app_id, scopes, …) |

If `peer_nodeid` is present, the member MUST check that the `RemoteNodeID` from the `CreateConnection` exchange equals it, and fail the connection otherwise. The target makes the same check (see `IncomingTransportConnection`).

The broker resolves `url` among the other members that have the server role and were granted the URL's scheme. A `nodeid` and a `nodename` in the URL MUST both match if both are present. A URL with neither matches every such member. If more than one member matches, the broker MUST refuse the request rather than choose one. A scheme that the broker handles itself, such as a mesh provider, MAY define its own resolution.

Errors:

| Error | When |
|---|---|
| `RobotRaconteur.InvalidArgument` | The URL is malformed, or matches more than one member |
| `RobotRaconteur.NodeNotFound` | No member matches, or policy hides the match from the requester |
| `RobotRaconteur.PermissionDenied` | The requester lacks the client role or the scheme, or policy refuses the connection |
| `RobotRaconteur.ConnectionError` | The target refused, did not answer, or disconnected |

The requester can stop waiting before the response arrives, because of a timeout or because the caller gave up. If a successful `direct` or `fd` response arrives after that, the member MUST report its `connection_id` with `ConnectionsClosed`. Otherwise the broker would keep the requester's side of the record until the control link closes.

**`ServicesChanged`**: the member's registered services changed. Request: `service_nonce` (`string`). Response: empty. A member with the server role MUST also send it after every successful handshake, including a reconnect, so that the broker has the current nonce.

**`ConnectionsClosed`**: `direct` streams of this member have ended, or their setup failed or was abandoned (for example before the `relay` fallback). Request: `connection_ids` (`uint64[]`). A member MUST report only streams of the current session. Response: empty. See §2.6.

**`ConnectionsResumed`**: the `direct` streams that survived a control link reconnect. Request: `connection_ids` (`uint64[]`). Response: `close_ids` (`uint64[]`), the ids the member MUST close. See §2.6.

**`QueryNodes`**: discovery. Request: `schemes` (`string{list}`). Response: four parallel `string{list}` elements `nodeids`, `nodenames`, `urls`, `service_nonces`. One row per (node, URL). URLs are node addresses such as `rr+workers:///?nodeid=<uuid>`. The member appends `service=RobotRaconteurServiceIndex` for discovery. Members MUST ignore URLs whose scheme is not one of the instance's schemes.

#### Broker → member

**`IncomingTransportConnection`**: accept a data stream.

| Request | Type | |
|---|---|---|
| `mode` | `string` | `direct`, `relay` or `fd` |
| `ticket` | `string` | Hex ticket the dialer will present |
| `connection_id` | `uint64` | Broker id for revocation |
| `url` | `string` | The URL the client used. Its scheme selects the connection URL reported to services |
| `listen_dir` | `string` | `direct`: optional override of the handshake `listen_dir` |
| `address` | `string` | `relay` and `fd`: optional override of the handshake `data_address` |
| `peer_nodeid`, `peer_nodename`, `peer_username` | `string` | Attested client identity |
| `verified` | `uint32` | `1` if the broker attests the client identity |
| `attrs` | `string{string}` | Broker attributes |

Response in `direct` mode: `address` (`string`), the listener path. Response in `relay` and `fd` mode: empty. The member then dials `address` itself (§3.3, §3.4).

If `peer_nodeid` is present, the target MUST check that the `RemoteNodeID` from the `CreateConnection` exchange equals it, and close the connection otherwise. It MUST also close the connection if the client sends a service message before `CreateConnection`, or a later message whose header carries a different `SenderNodeID`: a service takes the client's NodeID from the message header, so a check of `CreateConnection` alone can be bypassed. A malformed `peer_nodeid` fails the request; it MUST NOT be treated as absent. A broker MUST omit `peer_nodeid` and send `verified=0` when the Robot Raconteur peer on the stream is not the requesting member, for example when that member forwards connections for others.

In `direct` mode the broker MUST check that the returned `address` is inside the `listen_dir` it supplied, and fail the request otherwise.

A member that is not a server, or cannot listen in `direct` mode, answers with an error.

**`GetLocalNodeServices`**: request: optional `scheme` (`string`). Response: `services`, a `RobotRaconteurServiceIndex.ServiceInfo{int32}` map packed with the standard service index types (as returned by `RobotRaconteurServiceIndex.ServiceIndex.GetLocalNodeServices`), with connection URLs using `scheme` or the first accepted scheme. Also `service_nonce` (`string`).

**`CloseConnections`**: revocation. Request: `connection_ids` (`uint64[]`). The member closes every data stream with one of these ids, including streams still being set up: it closes a pending listener or dial, and refuses a ticket not yet accepted. After it answers, no stream with one of these ids may attach. The member MUST therefore remember the ids for the rest of the broker session, because a setup message for the same stream can still be on its way. It MAY limit how many it remembers (the reference members keep 4096). Unknown ids are not an error. Response: empty.

### 2.6 Connection ids and revocation

A `connection_id` identifies a data stream within one broker session (the handshake `session` element). Ids from different sessions are unrelated, even if equal. A member MUST keep the session with each stream, and apply `CloseConnections` only to streams of the current session. Likewise, it MUST NOT report a stream of an earlier session with `ConnectionsClosed` or `ConnectionsResumed`, because the broker may have given the same id to another stream. If the broker sends no `session`, every handshake starts a new one.

The broker keeps a record of each stream it arranged:
- It ends a `relay` record itself when the stream ends.
- For `direct` streams, both members send `ConnectionsClosed`. A report releases only the reporting member's side, so a member cannot end the broker's ability to revoke the stream at the other end.
- The broker MUST NOT reuse an id within a session, even after its record is gone. Members refuse revoked ids for the rest of the session, so a reused id could refuse a valid stream. Ids are `uint64` so that a counter never runs out; a broker MUST NOT let its counter wrap. Ids are nonzero.
- The broker MUST NOT answer `RequestTransportConnection` with an id it has already revoked. It fails the request instead.

When a member's control link drops, the broker SHOULD keep its `direct` records for at least 30 s. After a reconnect:
1. If the session is unchanged, the member sends `ConnectionsResumed` with the ids of its surviving `direct` streams, including those still being set up. It sends the list even if it is empty, and the broker releases the member's side of every unlisted stream whose side was detached when the old link dropped. It MUST NOT release streams arranged on the new link, which can be set up before the list arrives. The broker accepts an id if its record names the member's NodeID as a party, and assigns that side to the new control link. It returns every other id, including ids revoked while the link was down, in `close_ids`.
2. If the session changed, the broker has no record of the older streams. They continue, but the broker can no longer revoke them. A broker that cannot accept this MUST set `close_direct_on_broker_loss`.

A broker that does not implement `ConnectionsClosed` or `ConnectionsResumed` answers `MemberNotFound`. The member then keeps its streams and carries on.

## 3. Data streams

### 3.1 Preface

The side that dials the data socket sends:

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | `RRMT` (ASCII) |
| 4 | 2 | versions, `uint16` little endian: bit mask of supported preface versions (`0x0001` V1) |
| 6 | 2 | ticket length, `uint16` little endian, 16–64 |
| 8 | n | ticket bytes |

The accepting side answers:

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | `RRMT` |
| 4 | 2 | version, `uint16` little endian: on status OK the selected version, a single bit; otherwise the acceptor's supported version mask |
| 6 | 2 | status, `uint16` little endian |

The acceptor selects the highest version bit set in both its supported mask and the dialer's `versions`, and answers status `2` if there is none. The dialer sends its ticket before it learns the selected version, so the ticket length and ticket keep this layout in every preface version; a later version can change only what follows the reply. The dialer MUST refuse an OK reply whose version is not a single bit it offered.

The dialer MUST NOT send anything after its preface until it has read the reply.

Status codes: `0` OK, `1` bad ticket, `2` unsupported version, `3` expired, `4` malformed. On any non-zero status the acceptor closes the socket. The acceptor MUST compare tickets in constant time. The reference member applies a 5 s timeout to the accept-side preface. On the dial side the timeout is 10 s for the requester, 5 s for a target dialing in `relay` mode, and 10 s up to the hand-off record for a target in `fd` mode (§3.4).

After status OK the stream carries Robot Raconteur stream framing. The Robot Raconteur client (the requester A in §3.2 and §3.3) sends `CreateConnection`.

Tickets are generated by the broker from a cryptographic random source, at least 128 bits, and are single use.

### 3.2 `direct` mode

1. Member A sends `RequestTransportConnection(url)`. The broker resolves the URL to member B.
2. The broker sends B `IncomingTransportConnection{mode=direct, ticket, …}`.
3. B creates a **one-shot** AF_UNIX listener in `listen_dir`, named `<16 random characters>.sock`, with mode 0600, and answers with its path. `listen_dir` is a broker-private directory (0700 or ACL'd) and never the LocalTransport `by-nodeid` tree. It MUST be an absolute path, because members can have another working directory. The broker MUST keep the `listen_dir` path short enough for the listener path to fit in `sun_path`. The separator and name add 22 bytes, which leaves 85 bytes for `listen_dir` on Linux and Windows and 81 on macOS.
4. The broker answers A with `{direct, path, ticket}`.
5. A connects and sends the preface. B accepts **one** connection, then closes and unlinks the listener before reading the preface. B checks the ticket and answers. On OK, B attaches as Robot Raconteur server and A as client.
6. If nothing connects within 10 s, B closes and unlinks the listener.

The broker MUST wait for B's answer before answering A, so B's listener exists by the time A dials.

**Client retry.** B's listener exists before A receives the answer, so the retry is a safety net for a listener that is not ready or has gone away (B exited, or the listener timed out). On "listener not there" errors (`ENOENT`, `ECONNREFUSED`, `EAGAIN`/`EWOULDBLOCK` and their Windows equivalents), A retries the connect with a backoff of 10, 20, 40 ms…, for about 2 s in total.

**Relay fallback.** When the retries run out, or immediately on any other connect error (for example `EACCES`, when A may not access `listen_dir`), A sends `RequestTransportConnection` once more with `prefer=relay`. A never retries or falls back after the preface was sent or after a ticket rejection.

If B answers the `direct` request with an error, for example because it cannot create a socket in `listen_dir`, the broker SHOULD arrange the connection in `relay` mode instead, with a new `connection_id` and new tickets. It MUST NOT do so if the connection was revoked meanwhile, and SHOULD NOT if B did not answer or disconnected. Both attempts together SHOULD stay within the time that the broker allows for one, because A is waiting for the answer.

### 3.3 `relay` mode

- The requester A dials the `address` from the `RequestTransportConnection` response and sends its ticket.
- The target B, on `IncomingTransportConnection{mode=relay}`, dials `address` (or the handshake `data_address`) and sends its ticket.
- The broker pairs the two streams and pipes bytes in both directions. It MAY buffer, inspect or meter the stream.
- The broker answers each preface without waiting for the other side, so status OK does not mean that the peer has connected. A dialer MUST apply its own timeout to the `CreateConnection` exchange.
- Unused tickets expire. The reference brokers use 30 s. When one side's ticket expires unused, the broker closes the other side if it is waiting.

The broker MUST choose `relay` mode when the target reported no `can_listen` capability, when `prefer=relay` was requested, or when its policy requires seeing the traffic (metering, per-message scope enforcement, remote peers).

### 3.4 `fd` mode

In `fd` mode both members dial the broker, as in `relay` mode, and the broker then passes the requester's socket to the target with `SCM_RIGHTS`. The two members end up with a socket between them, as in `direct` mode, but without a listener: the target needs no `listen_dir` and no socket file, nobody waits for a listener to appear, and the target can run where it cannot create sockets in the filesystem.

**Availability.** `fd` mode needs `SCM_RIGHTS`, so it exists only on POSIX systems. A member reports `fdpass` (§2.4) only if it implements this section as requester and as target. A member on Windows MUST NOT report it. The broker MAY choose `fd` mode instead of `direct` when both members reported `fdpass` and the broker has a `data_address`. It MUST NOT choose `fd` mode where §3.3 requires `relay`, because it does not see the traffic after the hand-off. A member that did not report `fdpass` and is sent `fd` mode treats it as an unknown mode.

1. A sends `RequestTransportConnection(url)`. The broker resolves the URL to B and issues one ticket for each side.
2. The broker sends B `IncomingTransportConnection{mode=fd, ticket, …}`, with an optional `address` as in `relay` mode. B answers with an empty response, then dials `address` (or the handshake `data_address`) and sends a preface with its ticket.
3. The broker answers A with `{fd, address, ticket}`. A dials `address` and sends a preface with its ticket, as in `relay` mode.
4. The broker reads A's preface and checks the ticket. On an error it answers A with the status and closes the socket (§3.1). On success it does **not** answer A: B does, in step 6.
5. When the broker holds both sockets, it answers B's preface with status OK and then sends B the **hand-off record** on the same connection, with A's socket attached to the record as `SCM_RIGHTS` ancillary data. Then it closes its copy of A's socket and its connection to B.
6. B checks the received socket, selects the preface version from A's `versions` (carried in the hand-off record) and its own, and answers A's preface on that socket with the §3.1 reply. On status OK, B attaches as Robot Raconteur server and A as client, as in `direct` mode.

Hand-off record, broker to B:

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | `RRMH` (ASCII) |
| 4 | 2 | A's `versions` mask from A's preface, `uint16` little endian |
| 6 | 2 | reserved, `0` |

The record follows the preface version selected between B and the broker. A later preface version can change it.

**Broker rules.**
- The broker MUST read exactly A's preface (8 bytes plus the ticket) from A's socket and nothing more, so that the passed socket starts at A's next byte. A sends nothing more before the reply (§3.1).
- It MUST send nothing on B's connection after the hand-off record.
- While it holds a socket waiting for the other side, it applies the ticket expiry of §3.3. When the other side's ticket expires, it answers the waiting side with status `3` (expired) and closes it.
- If the connection is revoked before step 5, the broker closes the sockets it holds. After step 5 it holds none and revokes with `CloseConnections`, as in `direct` mode.
- If B answers the `fd` request with an error, the broker SHOULD fall back to `relay` mode on the terms of §3.2.

**Target rules.**
- B MUST read its data connection with `recvmsg` and a control buffer for at least one descriptor, from the first byte of the preface reply on, because a plain read can discard ancillary data. It uses `MSG_CMSG_CLOEXEC` where available, and otherwise sets `FD_CLOEXEC` on a received descriptor at once.
- Exactly one descriptor MUST arrive, attached to the hand-off record. If the control data is truncated (`MSG_CTRUNC`), holds anything else, or arrives with other bytes, B closes every descriptor it received and the connection, and the stream fails.
- B MUST check that the descriptor is an AF_UNIX stream socket, and close it otherwise.
- B applies a 10 s timeout from its dial to the hand-off record, because the broker waits for A before it answers.

**Requester rules.** A dials and sends its preface as in `relay` mode. Because the reply comes from B, status OK means that B holds the socket. A connect error in `fd` mode is handled as in `relay` mode, without retries or fallback, because `prefer=relay` would dial the same address.

After the hand-off, an `fd` stream is a `direct` stream for every other purpose: the broker's records, `ConnectionsClosed`, `ConnectionsResumed`, `CloseConnections`, `close_direct_on_broker_loss`, survival of broker loss and the checks of §4. The connection attribute `mode` is `fd`.

The reference members do not implement `fd` mode yet and do not report `fdpass`.

## 4. Security and attestation

- A member reports a peer as verified (`IsSecurePeerIdentityVerified`) only if the broker sent `verified=1` with a non-empty `peer_nodeid`, **and** the peer NodeID from the Robot Raconteur handshake equals it. A NodeID in the URL never makes a connection verified.
- `verified=1` means that the peer is the member registered under that NodeID at this broker. It does not by itself prove that the member is entitled to the NodeID: under the default policy, any admitted member can register any NodeID not currently in use, including that of a node that is offline. Where members do not trust each other, the broker SHOULD bind NodeIDs to credentials (for example per-member tokens, or inherited sockets with assigned identities), and otherwise SHOULD send `verified=0`.
- Services that require verified clients (for example `PasswordFileUserAuthenticator` with `require_verified_client`) accept managed connections on the same terms. Operators should rely on this only if the broker binds NodeIDs as above.
- Broker attributes are exposed per connection (`GetConnectionAttributes`): `mode`, `scheme`, `connection_id`, `verified`, `peer_nodeid`, `peer_nodename`, `peer_username`, and each `attrs` entry as `attr.<name>`.
- The broker can revoke connections it arranged with `CloseConnections`. It cannot observe or cut `direct` and `fd` streams otherwise, so metered or scope-enforced traffic MUST use `relay` mode.

### 4.1 Broker identity

The broker's NodeID, sent in the `ManagedConnect` response header, identifies the broker to its members. A broker MAY designate **one** member, the *broker identity member*, to serve Robot Raconteur services on the broker's behalf (for example a management service). The broker itself does not need to speak Robot Raconteur: the designated member is an ordinary node run by the broker's owner.

- The broker designates the member out of band: by its policy, or because the member joined on a socket the broker trusts (inherited socket or in-process socketpair). A member cannot ask to be designated.
- The designated member is registered with the broker's NodeID. A designated member that already has another NodeID, or that requests a different one in the `nodeid` element, is refused with `RobotRaconteur.PermissionDenied`.
- If the designated member joins by path, and so can outlive the broker, the broker MUST keep the same NodeID across restarts. Otherwise the member would return with the old NodeID and always be refused.
- No other member may register the broker's NodeID (§2.3). A second designated member is refused with `NodeIDAlreadyInUse`.
- Otherwise the designated member is a normal member: it is routed, discovered and attested like any other.
- Without a designated member, a connection request for the broker's NodeID fails with `NodeNotFound`.

To reach the broker, a client connects to `<scheme>:///?nodeid=<broker NodeID>&service=<name>`, using a scheme of the same member instance, and MAY check that the connection's verified peer identity equals the broker's NodeID. Unless the designated member joins by path (see above), the broker's NodeID may change when the broker restarts, so clients read it again after a control link reconnect. Clients MUST NOT identify the broker by NodeName, which members choose. The reference C++ member provides `GetBrokerNodeID()` and `GetBrokerServiceURL(service)`, which builds this URL.

## 5. Member behaviour

- **Routing.** An instance claims only its own schemes. Several instances may be registered on one node with disjoint schemes. Constructing an instance whose schemes overlap another live instance on the same node is an error. A scheme matches `^[a-z][a-z0-9+.-]*$`. Built-in schemes (`rr+local`, `rr+tcp`, `rrs+tcp`, `rr+ws`, `rrs+ws`, `rr+wss`, `rrs+wss`, `rr+intra`, `rr+usb`, `rr+pci`, `rr+bluetooth`, `rr+quic`, `rrs+quic`, `tcp`) are reserved.
- **Server listen URLs** are `<scheme>:///?nodeid=<uuid>` for each accepted scheme while connected.
- **Connection URL** reported to services for an incoming stream is `<scheme>:///`, using the scheme of the client's URL.
- **Reconnect.** After a successful first start, a member reconnects a lost control link every `reconnect_period` (reference default 5 s). A member on an inherited socket cannot reconnect. A member MAY also offer to start without a broker and connect in the background, for a broker that is started later (the reference members' `connect_in_background` option). Such a member applies its requested NodeName and NodeID when it starts, if the node has none, because the node is used before the broker can assign one.
- **Privacy.** A member writes no LocalTransport info files, opens no TCP listener and is not announced, except through other transports the program starts itself.

## 6. Bootstrapping: `ROBOTRACONTEUR_MANAGED_BROKERS`

A broker that launches a process sets:

```
ROBOTRACONTEUR_MANAGED_BROKERS=<entry>[;<entry>...]
<entry>  = <scheme>[,<scheme>...]@<target>[#<token>]
<target> = <AF_UNIX socket path> | fd:<N>
```

- The socket path MUST be absolute, because the child can have another working directory. A broker whose control socket path was configured as a relative path MUST convert it first.
- `fd:N` is a connected AF_UNIX stream socket inherited by the child. It is not supported on Windows. A member MUST set close-on-exec on the descriptor when it takes it, so that its own children do not share the control link.
- The token is everything after the last `#`. A path may therefore contain `#` only if a token follows. Tokens MUST NOT contain `;`, `#` or whitespace, and paths MUST NOT contain `;`.
- Empty entries are ignored. Whitespace around entries and schemes is trimmed.
- A scheme MUST NOT appear in more than one entry.
- A broker that launches a child passes on the inherited value with its own entry appended, so nested brokers work. First it MUST remove:
  - every inherited `fd:` entry, because the descriptor belongs to the launching process and not to the child;
  - its own schemes from the remaining entries, and any entry left with no schemes. The nearest broker therefore wins.
- A member that launches other processes SHOULD likewise remove `fd:` entries from their environment.

`ManagedTransport::CreateFromEnvironment(node)` creates, registers and starts one instance per entry and returns them, or returns an empty list if the variable is unset. It is all or nothing: if any entry is invalid or fails to start, it closes the instances it already started and reports the error.

## 7. Versioning

Both versions are bit masks, negotiated so that peers supporting different version sets settle on the highest one they share, as `CreateConnection` does for message formats:
- The control protocol version is a bit of the Control capability page, negotiated in the handshake (§2.4).
- The preface version is a bit of the preface `versions` field (§3.1).

The two are independent; both are currently V1 (`0x1`). An implementation adds a version by setting another bit while it still supports the older ones, and drops a version by clearing its bit.

Changes that need no new version:
- New optional elements. Receivers MUST ignore unknown elements.
- New operations. Peers that don't know one answer `MemberNotFound`.
- New feature bits in the Member page or new pages in the reserved range. Receivers ignore unknown bits and pages.

## 8. Reference member options (C++)

`ManagedTransport(node, broker_address | fd, schemes, options)`, options as strings:

| Option | Default | |
|---|---|---|
| `token` | none | |
| `role` | `client,server` | |
| `nodename`, `nodeid` | none | Requested identity if the node has none |
| `can_listen` | `true` | `false` forces `relay` mode for incoming streams |
| `reconnect_period` | `5000` | ms, `0` disables |
| `start_timeout` | `10000` | ms for `Start()` |
| `connect_in_background` | `false` | `true`: `Start()` returns at once, and the transport tries to connect every `reconnect_period` until a broker answers. Needs a nonzero `reconnect_period` and a socket path. `nodename` and `nodeid` are applied to the node at `Start()` |
