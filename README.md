# Distributed storage filesystem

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

After this configurations, the program is ready to run. Refer to the section 4.1 of the following [document](reporte/Proyecto%20Reporte.pdf) for further configurations done on `server.config`

You may now run

```bash
python server.py
```

on the project path.

### Middleware installation

It is recommended to setup the middleware on the main server. Preferably, this server must have electricity redunancy and enough capacity to answer multiple queries at once. 

This program does not need further configurations, if you had setted the virtual environment and the `.env` file, you are good to go with:

```bash
python middleware.py
```

Further configuration for `middleware.config` can be consulted on the section 4.1 of the following [document](reporte/Proyecto%20Reporte.pdf).

### DNS installation

It is recommended to setup the DNS in the same server where the middleware will run. Note that the DNS is the only non-redundant service in the whole infrastructure and this may represent a limitation.

If the `.env` is setted and so is the virtual environment, you may run:

```bash
python dns.py
```

### Client installation

Be sure ssh is enabled in your computer as sftp requires this service to stablish communications. Once you have done this, run

```bash
python grafica2.py
```

The client will be enabled by acceding to localhost in your favorite browser. Further configuration for `client.config` may be seen on the section 4.1 of the following [document](reporte/Proyecto%20Reporte.pdf).

## How to use?

## Credits

- [Frida Fernandez](https://github.com/Fridafm) (**System designer**) Middleware development
- [Daniel Rosas](https://github.com/DIRM2705) (**System designer**) Server and DNS development
- [Itzel Fuentes](https://github.com/fuentesitzel783-cloud) (**UI/UX**) Client development