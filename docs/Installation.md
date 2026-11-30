---
title: Installation
---

# Prerequisites
### System Requirements
- UNIX-like Operating System
  - Linux (most extensively tested)
  - macOS and Windows (WSL) are supported
<p>
- Web Browser
  - Firefox most tested, Chrome &amp; Edge &amp; Safari ok, DuckDuckGo &amp; Opera never tested.
  - Also works on mobile devices: tested on iPad

### Docker Installation Requirements
<p>
- Git
- Docker and Docker Compose

### Native (no container) Installation Requirements
<p>
- Git
- Python 3
  - Version 3.11 or higher (oldest not end-of-life)
  - Virtual environment (venv) recommended


# Docker Installation
## Using Pre-built Images (Linux, Windows WSL, Mac)

### Initial Setup
No local installation is required. Simply pull a SlowDash image from one of these official repositories:

- DockerHub: [slowproj/slowdash:TAG](https://hub.docker.com/r/slowproj/slowdash/tags)
- GitHub Container Registry: [ghcr.io/slowproj/slowdash:TAG](https://github.com/slowproj/slowdash/pkgs/container/slowdash)

Select either a specific version tag from the repository or use `latest` for the most recent stable release.

### Updating Docker Images
For users of the `:latest` tag from DockerHub or GitHub Container Registry, update to the newest version by running `docker pull`
```console
$ docker pull slowproj/slowdash:latest
```


## Building Images Locally
### Initial Setup
```console
$ git clone https://github.com/slowproj/slowdash.git
$ cd slowdash
$ make docker
```

Alternatively, you can execute these commands manually:
```console
$ git clone https://github.com/slowproj/slowdash.git --recurse-submodules
$ cd slowdash
$ docker build -t slowdash .
$ docker build -t slowpy-notebook -f ./lib/slowpy/Dockerfile ./lib/slowpy
```

### Updating Local Images
```console
$ cd PATH/TO/SLOWDASH
$ make update
$ make docker
```

Or execute these commands manually
(Important: Always include `--recurse-submodules` to avoid common integration issues):
```console
$ cd PATH/TO/SLOWDASH
$ git pull --recurse-submodules
$ docker rmi -f slowdash slowpy-notebook
$ docker build -t slowdash .
$ docker build -t slowpy-notebook -f ./lib/slowpy/Dockerfile ./lib/slowpy
```


# Native (no container) Installation
## Setup
### Using Virtual Environment (Recommended)
This installation method keeps all files contained within the git-cloned directory. You can completely remove the installation by deleting this directory.
```console
$ git clone https://github.com/slowproj/slowdash.git --recurse-submodules
$ cd slowdash
$ make
```

This will create a bash file to set environment variables. `source` it to include the settings:
```console
$ source PATH/TO/SLOWDASH/bin/slowdash-bashrc
```
The contents of the file look like this:
```bash
export SLOWDASH_DIR=/PATH/TO/SLOWDASH
export PATH=$SLOWDASH_DIR/bin:$PATH
alias slowdash-activate-venv="source $SLOWDASH_DIR/venv/bin/activate"
unalias slowdash 2> /dev/null
```
This adds `PATH/TO/SLOWDASH/bin` to `PATH`, which makes the `slowdash`, `slowdash-task`, and `slowdash-update` commands available. (The `unalias` line removes the `slowdash` alias defined by older versions.)

For permanent installation, it might be convenient to include the `source` command in the `.bashrc` (or `.zshrc` on Mac) file at your home directory.

### System-wide Installation
```console
$ git clone https://github.com/slowproj/slowdash.git --recurse-submodules
$ cd slowdash
$ make without-venv
$ pip install -r requirements.txt
```
Then activate the environment:
```console
$ source bin/slowdash-bashrc
```

## Verifying Installation
Verify your installation by running:
```console
$ slowdash -h
Running in venv at /PATH/TO/SLOWDASH/venv
usage: 
  Web-Server Mode:      slowdash.py [Options]
  Command-line Mode:    slowdash.py [Options] COMMAND

SlowDash Version 261129 "Mamquam"

positional arguments:
  COMMAND               API query string. Ex) "content", "channels", "data/CHANNELS?length=LENGTH"

options:
  -h, --help            show this help message and exit
  -p PORT, --port PORT  port number for web connection; command-line mode without this option
  --project-dir PROJECT_DIR
                        project directory (default: current dir if not specified by SLOWDASH_PROJECT environmental variable)
...
```

Test the web interface by starting the server. Without the `--port` option, the server listens at the default port 18881. You'll see an error message about the missing project directory, which is expected at this stage:
```console
$ slowdash
Running in venv at /PATH/TO/SLOWDASH/venv
26-11-29 05:18:11 ERROR: sd_project.py:105 update():   unable to find Slowdash Project Dir: specify it with the --project-dir option, set the SLOWDASH_PROJECT environmental variable, or run the slowdash command at a project directory
26-11-29 05:18:11 INFO: sd_project.py:55 __init__():   Mesh URL: None
Listening at port 18881 (ASGI HTTP)
```
```console
$ firefox http://localhost:18881
```
If successful, you'll see this configuration notice:

<img src="fig/QuickTour-Welcome.png" style="width:40%">

Press `Ctrl`-`c` to stop the server.

## Updating Installation
After verson 261129 "Mamquam",
```console
$ slowdash-update
```
This updates the installation in place.

If the update might break the existing system, the current installation can be kept with the `--keep` option:
```console
$ slowdash-update --keep
```
The current installation is renamed with its version, such as `PATH/TO/SLOWDASH_261129_Mamquam`, and a fresh installation is made at the original location.
To switch between the versions, `source` the `slowdash-bashrc` of the one to use:
```console
$ source PATH/TO/SLOWDASH_261129_Mamquam/bin/slowdash-bashrc    # previous version
$ source PATH/TO/SLOWDASH/bin/slowdash-bashrc                   # new version
```

To use a specific version, instead of the latest one, specify the git tag of the version with the `--tag` option (it can be combined with `--keep`):
```console
$ slowdash-update --tag 261129
$ slowdash-update --keep --tag 261129
```
If the tag does not exist, the latest tags are listed.
While a tag is used, `slowdash-update` without `--tag` cannot update the installation in place; use `--tag` to switch to another version, or `--keep` to make a fresh installation of the latest one.

Instead of using `slowdash-update`, to update manually (in place), use `make`:
```console
$ cd PATH/TO/SLOWDASH
$ make update
```
or execute the following (Important: always include `--recurse-submodules`; otherwise sources of different versions are mixed, which makes debugging very difficult):
```console
$ cd PATH/TO/SLOWDASH
$ git pull --recurse-submodules
$ make
```
Running `make` is always safe, even if no updates are needed.


# Browser Cache Management
After updating the SlowDash server, you may need to clear your browser's cached scripts. To force a cache refresh, hold down the `Shift` key while clicking the reload button on any SlowDash page ("hard refresh": the procedure might be different depending on the browser).
