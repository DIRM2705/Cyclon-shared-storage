# Cyclon shared storage

![cyclon-logo](docs/imgs/Cyclon%20File.png)

Sharing files is a common task in a wide variety of workplaces around the globe. Using a cloud service may seem enough, nonetheless, besides big costs, corporations must share the ownership of their data. Thus, a small platform based on an scalable infrastructure results a feasible alternative for solving this problem.

## Installation

### Considerations

The installation requires four components: The DNS, middleware service, storage servers and clients.

A phyiscal computer must have exclusively one storage server, hereinafter, a computer can run simultaneously multiple instances of any other component. The following figure represents the suggested architecture:

```mermaid
flowchart TB
    DNS["DNS"]
    CLI["Client"]
    MID["Orchestrator<br/>middleware<br/>(active)"]
    SRV["Storage<br/>servers"]
    PAS["Middleware<br/>(passive)"]

    CLI -->|gRPC| MID
    CLI -->|gRPC| DNS
    MID -->|gRPC| DNS
    SRV -->|gRPC| DNS
    MID -->|gRPC| SRV
    CLI -->|sftp| SRV
    SRV -->|"gRPC (replica)"| SRV
    MID -.->|file table copy| PAS

    classDef client fill:#d9e4f7,stroke:#000,stroke-width:2px;
    classDef server fill:#fbf3c4,stroke:#000,stroke-width:2px;
    classDef passive fill:#e0e0e0,stroke:#000,stroke-width:2px;
    classDef dns fill:#fde0c0,stroke:#000,stroke-width:2px;
    classDef active fill:#d3f0d3,stroke:#000,stroke-width:2px;

    class CLI client;
    class SRV server;
    class PAS passive;
    class DNS dns;
    class MID active;
```

*Figure 1. Cloud storage architecture: components and communication protocols.*

It is recommended to previously install `uv` as python project manager as this guide will rely on its commands for simplicity sake.

### General startup

Clone this repository and create a virtual environment with:

```bash
git clone git@github.com:DIRM2705/NubeSOII.git
uv sync
```

to create a virtual environment. Then, select a server where the DNS will be allocated and write down its ip and a free port in a `.env` file with the following structure:

```env
DNS_NAME=IP
DNS_PORT=PORT
```

### Storage Server Installation

Storage servers where done to run on Ubuntu or Arch, running them on any other system is discouraged.

First, run the following script

```bash
sudo bash sftp_script.bash
```

This will setup sftp and ssh with restricted permissions. Moreover, it will create a user (usr1) to which all users will be mapped during the sftp transactions. The permissions are the following:

- Read and Write on the directory `/srv/sftp/usr1/uploads`
- Exclusive authorization using public keys

Once the permissions are setted, one must decide which user will be running the script as it may also need permissions for the upload folder (trough access lists), and a directory for temporal files.

**Note:** The .replication_tmp file is not created by the previous script and must be done explicitely.

```bash
sudo setfacl -R -m u:main_user:rwX /srv/sftp/usr1
mkdir /srv/sftp/usr1/.replication_tmp"
chmod 770 main_user /srv/sftp/usr1/.replication_tmp
```

After this configurations, the program is ready to run. Refer to the [How to use?](#how-to-use) section for further instructions.

### Middleware installation

It is recommended to setup the middleware on the main server. Preferably, this server must have electricity redunancy and enough capacity to answer multiple queries at once.

This program does not need further configurations, if you had setted the virtual environment move to the [How to use?](#how-to-use) section.

### DNS installation

It is recommended to setup the DNS in the same server where the middleware will run. Note that the DNS is the only non-redundant service in the whole infrastructure and this may represent a limitation.

Continue to the [How to use?](#how-to-use) section.

### Client installation

Be sure ssh is enabled in your computer as sftp requires this service to stablish communications. Once you have done this, run

```bash
client
```

This launches the Qt graphical client.

## How to use?

The usage of this system requires at least one server, however, three or more are recommended. It is important to note that a computer must have exclusively one server despite the program being able to run more that one at once.

### Setting up the infrastructure

Decide which server will host the DNS, the middleware and computers for the storage servers. While the DNS, middleware and one storage server can be run in the same machine, more than two servers must not be in the same physical server.

### Middleware config

The configuration for the middleware is loaded from the `middleware.config` file.

You may decide the maximum number of threads used for managing the file system by changing the value `fs_workers` as well as the threads used by the auth service by changing `auth_workers`. The config file has the following structure:

```INI
[Connections]
fs_workers = 
auth_workers =
```

#### Server config

The configuration for the storage service is loaded from the `server.config` file, with the following structure:

```INI
[Filesystem]
size = 
blocks_path = /srv/sftp/usr1/upload
```

Where size is the size of shared storage in bytes. And blocks_path the directory where the files will be uploaded. It is discouraged to change the blocks_path as all automatic configurations are done to expose the path `/srv/sftp/usr1/upload`.

The system splits files in 1 MB chunks, therefore, the size must be at least 1 MB. More information can be found on the [report document](docs/reporte.pdf)

#### Deploy

Run the DNS first, then you may run the servers and middleware service in the order you want with the following commands:

```bash
python dns.py
python middleware.py
python server.py
```

### Setting up the client

You can choose the maximum number of threads by changing the `max_workers` value. Additionally, you may change the timeout for uploading/downloading files. This is discouraged though. The format for the `client.config` file must follow the following format:

```INI
[Connections]
max_workers = 
timeout = 
```

Additionally, you can change the configurations when connecting as seen in the following figure:

![gui-config](docs/imgs/Config.png)

After configurating your client, run:

```bash
client
```

(Or `uv run client`)

### Performing operations

The main operations are on the upper part of the gui.

![client-operations](docs/imgs/Operations.png)

Pressing the upload and download buttons (green and blue respectively) to select a file to upload/download. Moreover, the delete button (red) removes the file and their replicas from all servers

### System design and implementation

If you are willing to contribute in the developement, a detailed explanation on the system design and implementation can be seen on the [report document](docs/reporte.pdf). Make sure to consult it before doing a pull request.

## Credits

- [Frida Fernandez](https://github.com/Fridafm) (**System designer**) Middleware development
- [Daniel Rosas](https://github.com/DIRM2705) (**System designer**) Server and DNS development
- [Itzel Fuentes](https://github.com/fuentesitzel783-cloud) (**UI/UX**) Client development
