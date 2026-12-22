<p align="center"><img src="../images/RRheader2.jpg"></p>

# Robot Raconteur Local Transport Standard

http://robotraconteur.com

http://github.com/robotraconteur

Copyright &copy; 2020 Wason Technology, LLC

*Robot Raconteur is a communication framework designed for use with robotics, automation, building control, and internet of things applications.*

## Abstract

The Local Transport is used to communicate between processes on the same machine. It uses UNIX sockets for communication, and files for discovery. The Local Transport can function as both a client and a server.

## Introduction

The Local Transport is used when nodes running on the same machine want to communicate between each other. The tranport uses UNIX sockets for communication, and files for discovery. UNIX sockets are widely supported on operating systems, including Linux, Mac OSX, and QNX. Until recently, Windows did not support UNIX sockets. Instead, Named Pipes had to be used. UNIX sockets were made available in Windows 10 update 1703. Robot Raconteur version 0.9.2 and greater now use UNIX sockets for Windows as well. If UNIX sockets are not available, the Local Transport is automatically disabled.

## Local Transport URLs

Local Transport servers are identified by some combination of NodeID and/or NodeName. If the desired node is run by the same user, the following URL format is used (See [Robot Raconteur Framework Architecture Standard](framework_architecture.md)):

    rr+local:///?nodeid=<nodeid>&nodename=<nodename>&service=<servicename>

For the Local Transport, the NodeID, NodeName, or both must be specified. If the desired node is run by a different user, the following URL format can be used:

    rr+local://<user>@localhost/?nodeid=<nodeid>&nodename=<nodename>&service=<servicename>

In most cases, the <user> in this URL will be `LocalService` on Windows and `root` on non-windows to access a system service, or the <user> will be the current user. It is recommended to always include the <user> when on an untrusted machine.

## NodeID Caching

When used as a server, the Local Transport may either be started by NodeID, or by NodeName. When started by NodeID, the node is not assigned a name. When started by NodeName, the Local Transport will retrieve the cached NodeID corresponding to the name from files on disk. The files are stored in the following locations:

| Operating System | User | NodeID file | Lock file |
| ---  | --- | --- | --- |
| Linux, OSX, and others | Normal user | `<USER_CONFIG_DIR>/nodeids/<NodeName>` | `<USER_RUN_DIR>/nodeids/<NodeName>.pid` |
| Linux, OSX, and others | root | `/etc/robotraconteur/nodeids/<NodeName>` if it exists (read only), otherwise `/var/lib/robotraconteur/nodeids/<NodeName>` | `<USER_RUN_DIR>/nodeids/<NodeName>.pid` |
| Windows | Normal user | `<CSIDL_LOCAL_APPDATA>\RobotRaconteur\nodeids\<NodeName>` | The NodeID file itself |
| Windows | System service | `<CSIDL_COMMON_APPDATA>\RobotRaconteur\nodeids\<NodeName>` | The NodeID file itself |

`<USER_CONFIG_DIR>` is `$ROBOTRACONTEUR_USER_CONFIG_DIR` if set, otherwise `$ROBOTRACONTEUR_USER_HOME/.config/RobotRaconteur` if `ROBOTRACONTEUR_USER_HOME` is set, otherwise `$XDG_CONFIG_HOME/RobotRaconteur` if `XDG_CONFIG_HOME` is set, otherwise `$HOME/.config/RobotRaconteur`. `<USER_RUN_DIR>` is defined in [Runtime Filesystem Directories and Files](#Runtime-Filesystem-Directories-and-Files).

*The directories for CSIDL_LOCAL_APPDATA and CSIDL_COMMON_APPDATA are retrieved using the SHGetFolderPath Win32 command.*

The NodeID files have the same name as the NodeName, and contain the NodeID in bracketed 8-4-4-4-12 format `{xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx}`. NodeNames must match the regular expression `^[a-zA-Z][a-zA-Z0-9_\.\-]*$`.

If no file is found for the specified NodeName, one should be generated with a random NodeID.

When in use, the NodeName must be locked. On Windows, the NodeID file is locked by opening it for writing with the following command:

    CreateFile(<path>, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ, NULL, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL | FILE_FLAG_DELETE_ON_CLOSE, NULL)

On Linux/OSX, the lock file `<USER_RUN_DIR>/nodeids/<NodeName>.pid` is opened and locked with the following command, and the process ID is written to it as a decimal string:

    fd1 = open(<path>, O_CLOEXEC | O_RDWR | O_APPEND | O_CREAT, S_IRUSR | S_IWUSR | S_IRGRP | S_IWGRP);
    struct ::flock lock;
    lock.l_type = F_WRLCK;
    lock.l_whence = SEEK_SET;
    lock.l_start = 0;
    lock.l_len = 0;
    fcntl(fd1, F_SETLK, &lock)

If the locking operating fails (on either Windows or other), it must be assumed that the NodeName is already in use. The attempt to open the server must be aborted.

**Note that this method of caching NodeIDs is used to assign the NodeID when using `ServerNodeSetup` in the core library.**

## Runtime Filesystem Directories and Files

Operating systems have the concept of "runtime" filesystem directories. These directories hold ephemeral data that is not persisted over time. Robot Raconteur uses these runtime directories to store UNIX sockets and the discovery files.

When running as a server, the Local Transport server can be configured to be "public" or "private". When running as "private", the UNIX sockets and discovery files are stored in a location that is only accessible by the same user. Run running as "public", the UNIX sockets and discovery files are stored in a location that can be accessed by all users belonging to the "robotraconteur" group.

Each user has a private run directory, `<USER_RUN_DIR>`:

| Operating System | Normal User | Root User / System Service |
| ---              | ---         | ---                        |
| Linux and others | `$ROBOTRACONTEUR_USER_RUN_DIR` if set, otherwise `$XDG_RUNTIME_DIR/robotraconteur` if `XDG_RUNTIME_DIR` is set, otherwise `/tmp/robotraconteur-run-<uid>` | `<SYSTEM_RUN_DIR>/root` |
| Mac OSX          | `$ROBOTRACONTEUR_USER_RUN_DIR` if set, otherwise `$TMPDIR/../C/robotraconteur` | `<SYSTEM_RUN_DIR>/root` |
| Windows          | `$ROBOTRACONTEUR_USER_RUN_DIR` if set, otherwise `<CSIDL_LOCAL_APPDATA>\RobotRaconteur\run` | `<SYSTEM_RUN_DIR>\root` |

The system run directory, `<SYSTEM_RUN_DIR>`, is `$ROBOTRACONTEUR_SYSTEM_RUN_DIR` if set, otherwise `/var/run/robotraconteur` on Linux and OSX, and `<CSIDL_COMMON_APPDATA>\RobotRaconteur\run` on Windows.

On Linux and OSX, if `ROBOTRACONTEUR_SYSTEM_PREFIX` is set, it is prepended to the default system directories (`/etc/robotraconteur`, `/var/lib/robotraconteur` and `/var/run/robotraconteur`). A directory set by its own `ROBOTRACONTEUR_SYSTEM_*_DIR` variable, such as `ROBOTRACONTEUR_SYSTEM_RUN_DIR`, is used as given.

*$XDG_RUNTIME_DIR is created by Systemd. It is typically a value like /run/user/1000, where 1000 is the UID of the user.*
*`/tmp/robotraconteur-run-<uid>` is used when `XDG_RUNTIME_DIR` is not set. It must be a directory owned by the user and accessible only by the user (mode 0700).*
*The directories for CSIDL_LOCAL_APPDATA and CSIDL_COMMON_APPDATA are retrieved using the SHGetFolderPath Win32 command.*
*The private user directories for Mac OSX are stored in the per user cache directories under /var/folders. The location is retrieved using the $TMPDIR environmental variable, moving to the parent directory, and moved to the cache directory named "C".*

The Local Transport uses the following directories:

| Mode | Discovery files (`<RR_LOCAL_DIR>`) | Socket directory |
| --- | --- | --- |
| Private | `<USER_RUN_DIR>/transport/local` | `<USER_RUN_DIR>/socket` |
| Public | `<SYSTEM_RUN_DIR>/transport/local/<username>` | `<SYSTEM_RUN_DIR>/transport/local/<username>/socket` |

The public directory for a user exists only if the computer has been set up for public Local Transport servers, normally by creating `<SYSTEM_RUN_DIR>/transport/local/<username>` with access for the "robotraconteur" group. A server opened in public mode fails if it does not exist. On Windows the public directory is only used if `<SYSTEM_RUN_DIR>` is owned by the current user or by LocalService.

It may be necessary to create the private directories if they do not exist. If created, these directories must have the appropriate permissions for their use. Private directories should only be accessible by the specified user, and public directories must be accessible by the "robotraconteur" group.

### `socket` directory

The UNIX socket address structure, `sockaddr_un`, has a path limit of 107 or less characters. This is an immediate problem on modern filesystems, when paths can very easily exceed this length. For this reason, a special socket directory is used to store all sockets opened by Robot Raconteur, as listed in the table above.

Sockets in the directory should be named with 16 random letters and numbers, with an extensions `.sock` . For example, a socket may have the following path:

    <USER_RUN_DIR>/socket/jABy7UNc04GPrPJZ.sock

Sockets should be deleted when closed.

### by-nodeid and by-nodename

Discovery files are stored in the by-nodeid and by-nodename directories.

    <RR_LOCAL_DIR>/by-nodeid/
    <RR_LOCAL_DIR>/by-nodename/

The files in these directories contain info files about the Local Transport servers that may be connected by clients, and PID files for locking. 

PID files contain the program ID of the server node, stored as a plain text decimal number.

The info file is stored in plain text, with a name and value pair on each line. The key and value are separated by a colon. The contents of the file are as follows:

| Name | Value Description |
| --   | --- |
| pid | The process ID of the program running the service as a decimal string |
| username | The username running the server process as a string |
| nodename | The NodeName as a string |
| nodeid | The NodeID as a 8-4-4-4-12 bracketed UUID string |
| socket | The file path to the socket accepting UNIX socket connections |
| ServiceStateNonce | The nonce of the service state |

An info and PID file is expected to be saved in the `by-nodeid` and `by-nodename` folders. The `by-nodeid` files should be saved with the filename composed of the NodeID as an unbracketed, lowercase 8-4-4-4-12 UUID (for example `0ae5e8d3-0f3b-4b5e-8b2c-6e1f2d3c4b5a.info`), with the extension `.pid` for the PID file, and `.info` for the info file. The `by-nodename` filenames should be composed of the NodeName string, with the extension `.pid` for the PID file, and `.info` for the info file.

When in use, the info and PID files should be locked. This is accomplished using the following command to open the file for writing on Windows:

    CreateFile(<path>, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ, NULL, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL | FILE_FLAG_DELETE_ON_CLOSE, NULL)

or locked using the following command on Linux/OSX:

    fd1 = open(<path>, O_CLOEXEC | O_RDWR | O_APPEND | O_CREAT, S_IRUSR | S_IWUSR | S_IRGRP | S_IWGRP);
    struct ::flock lock;
    lock.l_type = F_WRLCK;
    lock.l_whence = SEEK_SET;
    lock.l_start = 0;
    lock.l_len = 0;
    fcntl(fd1, F_SETLK, &lock)

If the locking operating fails (on either Windows or other), it must be assumed that the NodeName and/or NodeID are already in use. The attempt to open the server must be aborted.

Info and PID files are created in the `<RR_LOCAL_DIR>` for the mode the server is opened in: the private directory for a private server, or the user's public directory for a public server. A public server does not also create files in the private directory.

## Finding Service Nodes

The directories specified in the previous section are searched to find info files describing available service nodes. When a user specifies a URL, these directories should be interrogated to find the correct socket based on NodeID, NodeName, and user. When no user is specified, the current user's private directory, the current user's public directory, and the public directory of the system user (`root`, or `LocalService` on Windows) are searched, in that order. When a username is specified, the specified user's public directory should be searched. If the specified current user's public directory is also specified, the current user's private directory should also be searched.

When interrogating info files, the files must be open read-only avoiding the lock currently held by the Local Transport server. On Windows, the following command is used to open the files:

    CreateFile(<path>, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL)

on Linux, OSX, and others, use:

    open(<path>, O_CLOEXEC | O_RDONLY)

Once the correct info file has been found, the path to the socket can be extracted. Use the socket `connect()` command with a `sockaddr_un` address to connect.

## Normal Operation

The Local Transport uses the basic stream protocol, as discussed in [Robot Raconteur Basic Stream Protocol Standard](basic_stream_protocol.md), over UNIX sockets. Because UNIX sockets are perfectly reliable while programs are running normally, there is little need for error correction. UNIX sockets use the Berkeley sockets API, similar to TCP sockets. The "bind", "listen", and "accept" commands are used to accept incoming connection. The UNIX sockets are bound to a file within the socket directory as discussed previously. Clients use the info files contained in the `<RR_LOCAL_DIR>` directories to find the socket path for the specified node. The Berkeley socket "connect" command is used to establish a connection. Once connected, "send" and "recv" are used to transmit the messages using the basic stream protocol. The server should close the socket connection after transmitting a  DisconnectClientRet (110) message.

## Node Discovery

Node discovery uses Node Announce packets to detect other nodes, as discussed in [Robot Raconteur Node and Service Discovery Standard](discovery.md). For the Local Transport, the information to assemble Node Announce packets is stored in the info files, as described previously in this document. The Local Transport running on each process must emulate the behavior of node announce packets, either by periodically generating packets, or using a different method to maintain the cache of detected nodes. Changes in the available nodes or node states should be accomplished using file system event monitoring.
