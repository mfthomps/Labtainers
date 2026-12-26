# Labtainers on arm64

Labtainers images are published for amd64.  This directory documents what the framework needs to
run labs natively on arm64 Linux hosts (e.g., an Ubuntu arm64 VM on Apple Silicon), what was changed,
and what remains.  Behaviour on x86_64 is unchanged.  Per-lab status is in `LAB-STATUS.md`.

## What the framework does on arm64

* **Architecture.** `scripts/labtainer-student/bin/HostArch.py` names the architecture of the images
  Docker will run: that of the host, unless the standard Docker variable `DOCKER_DEFAULT_PLATFORM`
  names another (e.g., `linux/arm64` for an emulated run on an x86_64 host).
* **Registry.** `config/labtainer.config` accepts `ARM64_REGISTRY`.  When it is set and the
  architecture is arm64, it replaces `DEFAULT_REGISTRY`; otherwise it is ignored.  Image names and
  tags are unchanged: `<ARM64_REGISTRY>/<lab>.<container>.student` and `<ARM64_REGISTRY>/labtainer.<base>`.
  Pulls on x86_64 are untouched.  The setting ships as `ARM64_REGISTRY ssdollahite`, the Docker Hub
  namespace where the arm64 images built from this branch are published (see Images below).
  (The alternative, multi-architecture manifest lists under the existing `labtainers/` names, needs
  no registry setting but requires `InspectRemoteReg.py` to select a manifest by architecture, and
  can only be published by the owner of that namespace.)
* **Clear failure.** At lab start, an image whose architecture differs from the host's stops the
  start with a message naming the lab, the image and both architectures (`checkImageArch` in
  `labutils.py`).  Without it the containers start and each fails with an exec format error.
* **capinout.** `tool-src/capinout/mkit.sh` names the amd64 executable `capinout` as before and
  the executable for another architecture `capinout.<machine>` (`capinout.aarch64`).  On an x86_64
  system with `g++-aarch64-linux-gnu` it builds both, so one distribution serves both architectures.
  `CopyLabBin` installs the matching one as `/usr/sbin/capinout` in each container.
* **Labs that are x86_64 only.** `config/x86-only-labs.txt` lists them with a one-line reason.
  On a computer that is not x86_64 the lab start stops before any pull or container start and
  prints that the lab is available for x86_64 only, the reason, and where the list of labs that
  do run is.  The file is not read on x86_64.  The image check above remains the fallback for a
  lab that is not on the list.
* **Host install.** `setup_scripts/install-docker-ubuntu.sh` and `install-docker-debian.sh` name
  the Docker apt repository architecture with `dpkg --print-architecture` instead of `amd64`.

## Base images

The Ubuntu base images descend from two third-party images that are published for amd64 only:
`solita/ubuntu-systemd` (Ubuntu 16.04: `labtainer.base`) and `jrei/systemd-ubuntu:20.04`
(`labtainer.base2`).  `Dockerfile.labtainer.ubuntu-systemd` and `Dockerfile.labtainer.ubuntu-systemd2`
reproduce them from the multi-architecture `ubuntu:16.04` and `ubuntu:20.04` images.  The base
Dockerfiles take the parent as a build argument whose default is the image used until now:

    cd scripts/designer/workspace
    mkdir -p system/var/run/sshd        # an empty directory the network image adds; git does not keep it
    R=<arm64 registry>
    docker build -f ../base_dockerfiles/Dockerfile.labtainer.ubuntu-systemd -t $R/labtainer.ubuntu-systemd .
    docker build -f ../base_dockerfiles/Dockerfile.labtainer.base --build-arg systemd_base=$R/labtainer.ubuntu-systemd -t $R/labtainer.base .
    docker build -f ../base_dockerfiles/Dockerfile.labtainer.network --build-arg registry=$R -t $R/labtainer.network .
    docker build -f ../base_dockerfiles/Dockerfile.labtainer.ubuntu-systemd2 -t $R/labtainer.ubuntu-systemd2 .
    docker build -f ../base_dockerfiles/Dockerfile.labtainer.base2 --build-arg systemd_base=$R/labtainer.ubuntu-systemd2 -t $R/labtainer.base2 .

and so on down each chain (`--build-arg registry=$R`); `docs/arm64/tools/build-bases.sh <registry>`
does all of them in order.  Other changes to the base Dockerfiles:

* `gcc-multilib` (32-bit x86 builds) is installed only when the image architecture is amd64; it
  does not exist elsewhere.
* `labtainer.base` uses the distribution apt sources (ports.ubuntu.com) instead of the NPS mirror
  when the architecture is not amd64; the mirror carries amd64 only.
* `labtainer.base` pins `pip<21`.  The unpinned upgrade now fetches a pip that needs Python 3 and
  fails on Ubuntu 16.04 on any architecture.
* `labtainer.tap` and `labtainer.java` took their parent from the fixed `mfthomps/` namespace;
  they now take a `registry` argument that defaults to `mfthomps`.
* `Dockerfile.labtainer.grader2` builds a grader, `labtainer.grader2`, on the Ubuntu 20.04 chain.
  `Dockerfile.labtainer.grader` no longer builds on any architecture (it copies a file its parent
  has removed and installs Python 3.6 from a package archive that has dropped Ubuntu 16.04).
  `gradelab` finds the image through the registry in effect, so on arm64 it uses
  `<ARM64_REGISTRY>/labtainer.grader2`: off amd64 `gradelab` asks for `labtainer.grader2`
  (`HostArch.graderName`); on amd64 it uses `labtainer.grader` as before.
* `system/sbin/setup` is the host set-up script of `solita/ubuntu-systemd`, which the framework
  runs for Ubuntu 16.04 images (`docker run ... setup`).

Lab images are built with the unchanged `rebuild.py -b -L <lab>` on an arm64 host (or with
`DOCKER_DEFAULT_PLATFORM=linux/arm64` under qemu-user emulation).

The CentOS 7 chain (`labtainer.centos`, `centos.xtra`, `lamp`, `lamp.xtra`, `ldap`, `ldap-client`,
`mariadb`) builds for arm64 from the same Dockerfiles:

    docker build -f ../base_dockerfiles/Dockerfile.labtainer.centos-systemd -t $R/labtainer.centos-systemd .
    docker build -f ../base_dockerfiles/Dockerfile.labtainer.centos --build-arg systemd_base=$R/labtainer.centos-systemd -t $R/labtainer.centos .

* `Dockerfile.labtainer.centos-systemd` reproduces `centos/systemd` (amd64 only) from the
  multi-architecture `centos:7`.
* Off x86_64, yum uses the CentOS vault (altarch tree) and the Fedora archive of EPEL 7, since the
  NPS mirror is x86_64 only and the CentOS 7 mirror list is no longer served.
* `/sbin/login` in the workspace is an x86-64 executable (the Ubuntu login); off x86_64 the image
  takes the same program from `ubuntu:16.04` for its architecture.
* Differences off x86_64: no `leafpad` (no package); `labtainer.lamp` and `labtainer.mariadb` use the
  distribution's MariaDB server (the MySQL community and MariaDB repositories used on x86_64 do not
  serve CentOS 7 on arm64), with `mysqld.service` as an alias in `labtainer.lamp`.
* For any architecture: `pip<21` and `inotify_simple==1.2.1` are pinned (later releases need
  Python 3), and `centos.xtra` no longer fails when `/tmp/yum.repos.d` is absent.
* `labtainer.bird` builds on arm64 unchanged (BIRD 2.0.7 from source).

Not ported: `labtainer.kali`, `labtainer.metasploitable`, `labtainer.wine`,
`labtainer.ghidra`, and the Ubuntu 24.04 chain (`base3`, `network3`, `firefox3`), which no lab in
`labs/` uses.

## Host requirement

Ubuntu 16.04 containers need the cgroup v1 systemd hierarchy, on arm64 as on x86_64.
`install-docker-ubuntu.sh` sets `systemd.unified_cgroup_hierarchy=0` on the kernel command line;
on a host without it those containers freeze at start ("Failed to mount cgroup at
/sys/fs/cgroup/systemd").

## Images

The arm64 images are published on Docker Hub under `ssdollahite`, the registry named by
`ARM64_REGISTRY`, with the same repository names as on amd64 and under new repository names only
(no existing repository was written to).  The images of 62 labs are there; iptables, softplc,
mariadbtst, netflow, ossec, pcap-lib, remote-dns and sql-inject are not (see `LAB-STATUS.md`).
Published:

* bases: `labtainer.ubuntu-systemd`, `labtainer.base`, `labtainer.network`, `labtainer.network.ssh`,
  `labtainer.wireshark`, `labtainer.firefox`, `labtainer.tap`, `labtainer.netmon`, `labtainer.mysql`,
  `labtainer.java`, `labtainer.ubuntu-systemd2`, `labtainer.base2`, `labtainer.network2`,
  `labtainer.network.ssh2`, `labtainer.wireshark2` (all built for arm64 from this branch);
* `labtainer.grader2`;
* one `<lab>.<container>.student` image per container of each lab marked as-is in `LAB-STATUS.md`,
  each carrying the labels `publish.py` sets.

`arm64-images.csv` lists every arm64 image built so far with its size (the sizes include the
layers an image shares with its base).  `tools/push-arm64.sh` pushes one image
and refuses a repository name that already exists; for a lab image it adds the `version` and `base`
labels and the `base_image<id>` tag that `distrib/publish.py` gives a published image.

Publishing them instead as arm64 entries of multi-architecture manifests under the existing
`labtainers/` names would make `ARM64_REGISTRY` unnecessary; that requires the amd64 images to be
re-pushed as manifest lists and is a decision for the maintainer.

## Testing

### Native arm64

On an arm64 Ubuntu 24.04 machine (Docker with BuildKit, cgroup v2) `tools/build-bases.sh` built
the 25 base images, and `tools/labrun.py` with `tools/gradeall.py` then built, started, checked,
stopped and graded every lab that is not listed in `config/x86-only-labs.txt`.  Per-lab results
are in `LAB-STATUS.md` and `lab-runs.csv`.

* 63 labs built, started with every container up, and stopped with an archive.
* telnetlab, wireshark-intro, pubkey and network-basics were taken through their graded steps
  (`tools/steps/`): gradelab with the arm64 grader (`labtainer.grader2`) shows 3 of 3, 1 of 1,
  the three visited sites, and 2 of 2 goals.  The host is cgroup v2, so for telnetlab
  `rsyslogd`, `xinetd` and `sshd` were started by hand in the server.
* Ubuntu 20.04 containers report a running systemd.  The systemd state of Ubuntu 16.04 and
  CentOS 7 containers was not judged on that host (see Host requirement).
* Not built there: softplc2 (now listed as x86_64 only), and remote-dns, sql-inject, mariadbtst,
  pcap-lib and netflow for reasons that are not specific to arm64 (see `LAB-STATUS.md`).
* The BIRD sources are fetched from the address in `create_bird_image.sh` and, when that refuses
  the download, from `bird.nic.cz`.

On x86_64 with this branch, telnetlab, wireshark-intro and network-basics were built on the
published amd64 bases, taken through the same steps and graded with the published grader: 3 of 3,
1 of 1 and 2 of 2 goals.

### Emulated arm64 (earlier)

The development host is x86_64, so arm64 containers ran
under qemu-user emulation (`DOCKER_DEFAULT_PLATFORM=linux/arm64`); that host boots with cgroup v2
only, so the host requirement above was not met there for Ubuntu 16.04 containers on either
architecture.

| Lab | Architecture | Build | Start | Exercise | Stop | Grade |
| --- | --- | --- | --- | --- | --- | --- |
| telnetlab (2 containers, 16.04) | arm64, emulated | `rebuild.py -b -L` | framework; systemd did not start (host cgroup v2), `rsyslogd` and `xinetd` started by hand | telnet failed login, telnet and ssh logins, file viewed | `stoplab` | telnetview, sshview, failed_login: Y |
| telnetlab | x86_64 | published images | same host limitation, same manual start | same | `stoplab` | Y, Y, Y |
| wireshark-intro (20.04) | arm64, emulated | `rebuild.py -b -L` | framework, systemd running | Wireshark GUI opened `telnet.pcap` on an X display; `tshark` export | `stoplab` | extracted_packet: Y (arm64 grader) |
| wireshark-intro | x86_64 | published images (pulled) | framework | same | `stoplab` | extracted_packet: Y |
| pubkey (Firefox, 16.04) | arm64, emulated | `rebuild.py -b -L` | framework; Firefox started by the lab | three sites visited in Firefox | `stoplab` | visited 10; yahoo, usc, dav: Y |
| network-basics (2 containers, 20.04) | arm64, emulated | `rebuild.py -b -L` | framework, systemd running | ping, `arp` between containers | `stoplab` | arp: Y; ssh-dump not exercised (see below) |

* The arm64 containers ran the arm64 `capinout`, and grading used the artifacts it collected.
* The arch check was exercised on x86_64 with an arm64 image: the lab start stops with "The
  telnetlab lab cannot be run on this computer. Its image ... is built for arm64 processors, and
  this computer needs amd64."
* Under qemu-user emulation set-uid programs do not gain privilege, so `sudo` (network-basics
  `tcpdump`) and a 20.04 `sshd` session could not be exercised there.  This is a property of the
  emulation, not of arm64.
* `arm64-appliance/lab-test.sh` runs telnetlab end to end inside the arm64 appliance, where the
  kernel is arm64 and the cgroup v1 hierarchy is present.
* An appliance was built on 2026-12-24 with `LABTAINER_SOURCE=upstream` (upstream release
  v1.4.4o, no file of this branch inside) and booted under QEMU system emulation on an x86_64
  host: kernel command line and cgroup v1 hierarchy, Docker on cgroup v1, the gdm X11 session
  of `student`, NAT, and `labtainer` on the PATH were confirmed by `upstream-test.sh`.  That
  emulation was too slow to judge the GNOME desktop on screen or to reach Docker Hub over TLS.
* The commands in `arm64-appliance/README-appliance.txt` that replace the upstream tree with a
  checkout of this branch were run in that VM: clone, `ARM64_REGISTRY`, the `capinout.aarch64`
  build and a later `git pull` worked.  A lab start from the registry was not reached there.
* `arm64-appliance/lab-test.sh` (labs with systemd on cgroup v1 inside the appliance, telnetlab
  graded) has not completed in a VM: under that emulation the first-boot image load did not
  finish.  It needs an arm64 host or real hardware.
