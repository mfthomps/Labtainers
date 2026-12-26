# Lab status on arm64

Status of each lab in `labs/` for native arm64 hosts (e.g., Apple Silicon running an arm64 Linux VM).
The same data is in `lab-status.csv` and `lab-status.json`.  See `README.md` in this directory
for how the framework selects arm64 images and how the base images are built.

Status values:

* **as-is**: the lab's own files need no change.  It runs once arm64 builds of its base images and of
  the lab images exist; the base images build for arm64 from this branch.
* **small-change**: a change is still needed in the lab or in a base image, or the lab could not
  be verified.  The reason column says what.
* **cannot**: the lab depends on x86 execution (32-bit or x86-64 exploit semantics, x86-only
  third-party programs, Wine, an i386 root filesystem).  These labs are x86_64 only.  They are listed
  with a one-line reason in `config/x86-only-labs.txt`, and on an arm64 host the lab start stops
  before any pull with that reason.

Totals: 89 labs: 61 as-is, 9 small-change, 19 cannot (x86_64 only).  Built, started and stopped natively on arm64: 63.

## How to read the run columns

The three run columns record what was done with this branch, by mode.  The same records, one line
per lab and mode, are in `lab-runs.csv` (columns lab, arch, mode, result, run_id).

* **arm64 native**: an arm64 Ubuntu 24.04 machine (a self-hosted GitHub Actions runner, Docker with
  BuildKit, cgroup v2).  The base images were built there from this branch, then every lab not listed
  in `config/x86-only-labs.txt` was built, started, checked, stopped and graded.
* **arm64 emulated**: qemu-user on an x86_64 host (`DOCKER_DEFAULT_PLATFORM=linux/arm64`), from an
  earlier state of this branch.  Kept for reference; the native column supersedes it.
* **x86_64**: an x86_64 host with this branch, the lab images built on the published amd64 base
  images.
* No run in an arm64 appliance VM is recorded here yet.

The runs are made by `tools/labrun.py` and `tools/gradeall.py`: build with `rebuild.py -b -L`, start
with `labtainer <lab> -q -r`, check in every container the architecture, the systemd state, the
`capinout` program and a login shell of the lab user, stop with `stoplab`, then `gradelab` on the
archive.

* For telnetlab, wireshark-intro, pubkey and network-basics the lab's graded steps are performed
  (`tools/steps/<lab>.sh`) and the cell gives the goals met.  For the other labs no step is performed:
  "graded (empty table: no lab steps)" means gradelab produced its table, and "goals met n/m" on such
  a lab counts goals that hold without any student action.
* "gradelab error (a boolean goal with no results)": for some labs gradelab reports an error when a
  `boolean` goal refers to results the untouched lab does not have.  The same happens on x86_64
  with the published grader (seen with wireshark-intro, capabilities and db-access).
* "systemd skipped (cgroup v2 host)": the test hosts boot with cgroup v2 only.  Ubuntu 16.04 and
  CentOS 7 containers get no running systemd there on either architecture; they need the cgroup v1
  hierarchy that `install-docker-ubuntu.sh` configures.  Their systemd state was therefore not
  judged, and for telnetlab the services systemd would have started were started by hand, which the
  cell says.  Ubuntu 20.04 containers were checked and report a running systemd.
* Labs that failed to build natively for a reason that is not specific to arm64 (remote-dns,
  sql-inject, mariadbtst, pcap-lib, netflow) say so in the note column.

| Lab | Status | Base images | Reason / note | arm64 native | arm64 emulated | x86_64 |
| --- | --- | --- | --- | --- | --- | --- |
| acl | as-is | centos.xtra | CentOS 7 base chain builds for arm64 from this branch | built; started 1/1; systemd skipped (cgroup v2 host); stopped; gradelab error (a boolean goal with no results) | built; started 1/1; systemd not running; shell in each container; stopped; gradelab error | not run |
| arp-spoof | as-is | network2 wireshark2 |  | built; started 4/4; systemd running; stopped; graded (empty table: no lab steps) | built; started 4/4; systemd running; shell in each container; stopped; gradelab ran | build failed |
| backups | as-is | centos.xtra | CentOS 7 base chain builds for arm64 from this branch | built; started 1/1; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| backups2 | as-is | centos.xtra network | CentOS 7 base chain builds for arm64 from this branch | built; started 4/4; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| bird-bgp | as-is | bird netmon network tap | labtainer.bird builds for arm64 (BIRD 2.0.7 from source; the tarball is fetched as create_bird_image.sh does) | built; started 11/11; systemd running; 10 container(s) skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | built; started 11/11; systemd partial; shell in each container; stopped; gradelab ran | not run |
| bird-ospf | as-is | bird netmon network tap | labtainer.bird builds for arm64 (BIRD 2.0.7 from source; the tarball is fetched as create_bird_image.sh does) | built; started 12/12; systemd running; 11 container(s) skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| buf64 | cannot | base | x86-64 exploit lab: ships x86-64 shellcode (shell.asm) and the manual, exploit and grading assume the x86-64 stack layout | x86_64 only: stops at start with the message | not run | not run |
| bufoverflow | cannot | base | 32-bit x86 exploit lab: programs are built with gcc -m32 and the shellcode, stack layout and addresses are i386; arm64 has no 32-bit x86 execution | x86_64 only: stops at start with the message | not run | not run |
| capabilities | as-is | network |  | built; started 1/1; systemd skipped (cgroup v2 host); stopped; gradelab error (a boolean goal with no results) | built; started 1/1; systemd not running; shell in each container; stopped; gradelab error | built; started 1/1; systemd not running; shell in each container; stopped; gradelab error |
| centos-log | as-is | centos.xtra | CentOS 7 base chain builds for arm64 from this branch | built; started 1/1; systemd skipped (cgroup v2 host); stopped; gradelab error (a boolean goal with no results) | built; started 1/1; systemd not running; shell in each container; stopped; gradelab error | not run |
| centos-log2 | as-is | centos.xtra | CentOS 7 base chain builds for arm64 from this branch | built; started 2/2; systemd skipped (cgroup v2 host); stopped; gradelab error (a boolean goal with no results) | not run | not run |
| cgc | cannot | ghidra wireshark | DARPA CGC services and libraries are 32-bit i386 binaries (libcgc.so, libpov.so, i686 compat libraries); base is labtainer.ghidra | x86_64 only: stops at start with the message | not run | not run |
| cyberciege | cannot | wine | runs a Windows x86 program (CyberCIEGE) under Wine with i386 packages; no arm64 Wine in the base distribution | x86_64 only: stops at start with the message | not run | not run |
| db-access | as-is | base mysql network | labtainer.mysql installs mysql-server from the Ubuntu 16.04 archive, which has arm64 packages | built; started 5/5; systemd skipped (cgroup v2 host); stopped; gradelab error (a boolean goal with no results) | built; started 5/5; systemd not running; shell in each container; stopped; gradelab error | built; started 5/5; systemd not running; shell in each container; stopped; gradelab error |
| denyhost | as-is | network |  | built; started 2/2; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | built; started 2/2; systemd not running; shell in each container; stopped; gradelab ran | built; started 2/2; systemd not running; shell in each container; stopped; gradelab ran |
| dhcp-test | as-is | network |  | built; started 2/2; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | built; started 2/2; systemd not running; shell in each container; stopped; gradelab ran | built; started 2/2; systemd not running; shell in each container; stopped; gradelab ran |
| dmz-example | as-is | lamp network | CentOS 7 base chain builds for arm64 from this branch | built; started 10/10; systemd skipped (cgroup v2 host); stopped; gradelab error (a boolean goal with no results) | not run | not run |
| dmz-lab | as-is | lamp.xtra network | CentOS 7 base chain builds for arm64 from this branch | built; started 10/10; systemd skipped (cgroup v2 host); stopped; gradelab error (a boolean goal with no results) | not run | not run |
| dns | as-is | netmon network network2 tap |  | built; started 8/8; systemd running; 3 container(s) skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | built; started 8/8; systemd partial; shell in each container; stopped; gradelab ran | built; started 8/8; systemd partial; shell in each container; stopped; gradelab ran |
| file-deletion | as-is | base |  | built; started 1/1; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | built; started 1/1; systemd not running; shell in each container; stopped; gradelab ran | built; started 1/1; systemd not running; shell in each container; stopped; gradelab ran |
| file-integrity | as-is | centos.xtra | CentOS 7 base chain builds for arm64 from this branch | built; started 1/1; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| format64 | cannot | base | x86-64 exploit lab: the manual and grading assume the x86-64 calling convention and address layout | x86_64 only: stops at start with the message | not run | not run |
| formatstring | cannot | base | 32-bit x86 exploit lab (gcc -m32; i386 stack layout and addresses) | x86_64 only: stops at start with the message | not run | not run |
| gdb-cpp | as-is | base2 | debugs C++ source with gdb; any register or address shown in the manual differs on arm64 | built; started 1/1; systemd running; stopped; graded (empty table: no lab steps) | built; started 1/1; systemd running; shell in each container; stopped; gradelab ran | built; started 1/1; systemd running; shell in each container; stopped; gradelab ran |
| gdblesson | as-is | base | debugs C source with gdb; any register or address shown in the manual differs on arm64 | built; started 1/1; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | built; started 1/1; systemd not running; shell in each container; stopped; gradelab ran | built; started 1/1; systemd not running; shell in each container; stopped; gradelab ran |
| ghidra | cannot | base ghidra2 | the service under analysis (cadet01) is a 32-bit i386 executable that the server container runs, with i686 compat libraries; labtainer.ghidra2 has no Dockerfile in the repository and derives from the CentOS chain | x86_64 only: stops at start with the message | not run | not run |
| grassmarlin | cannot | wireshark | GrassMarlin 3.2.1 is distributed only as an amd64 .deb with bundled x86-64 native libraries | x86_64 only: stops at start with the message | not run | not run |
| grfics | cannot | base network wine | the hmi container runs a Windows x86 program under Wine (labtainer.wine, i386 packages) | x86_64 only: stops at start with the message | not run | not run |
| httplab | as-is | network |  | built; started 2/2; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | built; started 2/2; systemd not running; shell in each container; stopped; gradelab ran | built; started 2/2; systemd not running; shell in each container; stopped; gradelab ran |
| ida | cannot | base | IDA Free 7.0 is an x86-64 Linux installer (idafree70_linux.run) and the sample is built with gcc -m32 | x86_64 only: stops at start with the message | not run | not run |
| ida2 | cannot | base | IDA Free 7.0 is an x86-64 Linux installer (idafree70_linux.run) and the sample is built with gcc -m32 | x86_64 only: stops at start with the message | not run | not run |
| iptables | as-is | network | deprecated: the framework starts iptables2 in its place | built; start redirects to iptables2 (deprecated lab) | built; start redirects to iptables2 | built; start redirects to iptables2 |
| iptables-ics | as-is | firefox wireshark | its plc container builds OpenPLC_v3 from source; that build completes on arm64 | built; started 4/4; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | client images built; the OpenPLC build uses sudo, which does not work under qemu-user emulation: not verified | not run |
| iptables2 | as-is | network.ssh2 network2 wireshark2 |  | built; started 3/3; systemd running; stopped; gradelab error (a boolean goal with no results) | built; started 3/3; systemd running; shell in each container; stopped; gradelab error | build failed |
| kali-test | cannot | kali metasploitable | victim is labtainer.metasploitable (an i386 Ubuntu 8.04 root filesystem); labtainer.kali derives from kalilinux/kali-linux-docker, which is no longer published; ships an x86-64 geckodriver | x86_64 only: stops at start with the message | not run | not run |
| ldap | as-is | firefox network2 wireshark2 |  | built; started 4/4; systemd running; 1 container(s) skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | built; started 4/4; systemd partial; shell in each container; stopped; gradelab ran | built; started 4/4; systemd partial; shell in each container; stopped; gradelab ran |
| ldaptst | as-is | ldap ldap-client | CentOS 7 base chain builds for arm64 from this branch | built; started 2/2; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | built; started 2/2; systemd not running; shell in each container; stopped; gradelab ran | not run |
| liveforensics | cannot | fedora:24 | FROM fedora:24, published for amd64 only, plus the CERT forensics x86_64 RPM repository and an x86 memory image workflow | x86_64 only: stops at start with the message | not run | not run |
| local-dns | as-is | network wireshark |  | built; started 4/4; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | built; started 4/4; systemd not running; shell in each container; stopped; gradelab ran | not run |
| macs-hash | as-is | base |  | built; started 1/1; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | built; started 1/1; systemd not running; shell in each container; stopped | built; started 1/1; systemd not running; shell in each container; stopped; gradelab ran |
| mariadbtst | small-change | ldap mariadb mariadb-client | its ws container needs labtainer.mariadb-client, which does not build: the MariaDB repository script it downloads refuses the release (not specific to arm64) | build failed | not run | not run |
| metasploit | cannot | kali metasploitable | victim is labtainer.metasploitable (an i386 Ubuntu 8.04 root filesystem of deliberately vulnerable i386 services); labtainer.kali derives from kalilinux/kali-linux-docker, which is no longer published | x86_64 only: stops at start with the message | not run | not run |
| netflow | small-change | wireshark | does not build from source on any architecture: the large file named in config/bigexternal.txt is no longer downloadable; SiLK build on arm64 not verified | build failed | build failed (external file download) | not run |
| network-basics | as-is | network.ssh2 network2 |  | built; started 2/2; systemd running; lab steps done; stopped; graded, goals met 2/2 | built; started; ping and arp; stopped; graded (arp Y) | built; started 2/2; systemd running; lab steps done; stopped; graded, goals met 2/2 (native x86_64, this branch) |
| nix-commands | as-is | base |  | built; started 1/1; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| nmap-discovery | as-is | network |  | built; started 2/2; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| nmap-ssh | as-is | network |  | built; started 5/5; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| onewayhash | as-is | base |  | built; started 1/1; systemd skipped (cgroup v2 host); stopped; graded, goals met 1/7 | not run | not run |
| ossec | as-is | lamp.xtra network.ssh2 | builds on arm64, including the ossec-hids packages of the Atomicorp repository | built; started 3/3; systemd running; 1 container(s) skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| overrun | as-is | base2 | data-structure overrun in C; offsets shown in the manual may differ on arm64 | built; started 1/1; systemd running; stopped; graded (empty table: no lab steps) | not run | not run |
| packet-introspection | as-is | wireshark |  | built; started 1/1; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| parallel | as-is | base2 |  | built; started 1/1; systemd running; stopped; graded (empty table: no lab steps) | not run | not run |
| pass-crack | as-is | base |  | built; started 1/1; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| pcap-lib | small-change | wireshark | does not build from source on any architecture: the large file named in config/bigexternal.txt is no longer downloadable | build failed | build failed (external file download) | not run |
| pcapanalysis | as-is | wireshark |  | built; started 1/1; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| plc | small-change | base network | sys_management ships a prebuilt x86-64 plc executable (plc.c and build.sh are present): rebuild it for arm64 in the Dockerfile or at fixlocal; the lab builds and starts on arm64, the prebuilt program was not exercised | built; started 3/3; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | built; started 3/3; systemd not running; shell in each container; stopped; gradelab ran | not run |
| plc-app | small-change | base network | sys_management ships a prebuilt x86-64 plc executable (plc.c and build.sh are present): rebuild it for arm64 in the Dockerfile or at fixlocal; the lab builds and starts on arm64, the prebuilt program was not exercised | built; started 4/4; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| plc-forensics | as-is | network wireshark |  | built; started 2/2; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| plc-forensics-adv | as-is | network wireshark |  | built; started 2/2; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| plc-traffic | cannot | base firefox netmon tap wireshark | the netmon container installs the amd64-only GrassMarlin .deb; the hmi container also carries prebuilt x86-64 OpenPLC objects | x86_64 only: stops at start with the message | not run | not run |
| printf | cannot | base2 | studies i386 stack contents of printf (gcc -m32) | x86_64 only: stops at start with the message | not run | not run |
| pubkey | as-is | firefox | first test case (Firefox) | built; started 1/1; systemd skipped (cgroup v2 host); lab steps done; stopped; graded, goals met 4/10 | built; started; Firefox visited three sites; stopped; graded (visited 10, 3 sites Y) | built; started 1/1; Firefox 61 of the published amd64 base crashes its tabs on the test host, sites not visited (native x86_64, this branch) |
| quantum | as-is | java | labtainer.java builds for arm64 from this branch | built; started 1/1; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | built; started 1/1; systemd not running; shell in each container; stopped; gradelab ran | not run |
| radius | as-is | base centos.xtra network | CentOS 7 base chain builds for arm64 from this branch | built; started 5/5; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| remote-dns | small-change | network wireshark | does not build from this checkout on either architecture: buildImage.sh runs "chown root:root /var" as the lab user (same failure on x86_64) | build failed | not run | build failed (chown /var), native x86_64, this branch |
| retlibc | cannot | base | 32-bit x86 return-to-libc exploit lab (gcc -m32; i386 calling convention) | x86_64 only: stops at start with the message | not run | not run |
| routing-basics | as-is | lamp network2 | CentOS 7 base chain builds for arm64 from this branch | built; started 8/8; systemd running; 1 container(s) skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| routing-basics2 | as-is | lamp network | CentOS 7 base chain builds for arm64 from this branch | built; started 8/8; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| setuid-env | as-is | base | no architecture-specific content found | built; started 1/1; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| snort | as-is | firefox lamp.xtra network wireshark | CentOS 7 base chain builds for arm64 from this branch | built; started 7/7; systemd skipped (cgroup v2 host); stopped; gradelab error (a boolean goal with no results) | not run | not run |
| softplc | small-change | base | deprecated: the framework starts plc-traffic in its place, which is x86_64 only | built; start redirects to plc-traffic (deprecated lab), which is x86_64 only | built; start redirects to plc-traffic and stops with the x86_64-only message | not run |
| softplc2 | cannot | base firefox wireshark | its HMI needs python-wxgtk2.8, which the package archive named in its Dockerfile provides for x86 only | build failed (python-wxgtk2.8); x86_64 only | not run | not run |
| sql-inject | small-change | firefox lamp.xtra | a RUN in its Dockerfile appends to /etc/hosts, which BuildKit (the native host) mounts read-only; it built with the legacy builder under emulation (not specific to arm64) | build failed | built; started 2/2; systemd not running; shell in each container; stopped; gradelab error | not run |
| ssh-agent | as-is | network |  | built; started 3/3; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| ssh-tunnel | as-is | base2 network.ssh2 |  | built; started 9/9; systemd running; stopped; graded (empty table: no lab steps) | not run | not run |
| sshlab | as-is | network |  | built; started 2/2; systemd skipped (cgroup v2 host); stopped; graded, goals met 1/2 | not run | not run |
| ssl | as-is | network wireshark |  | built; started 5/5; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| strace | cannot | ghidra2 network2 | the-client derives from labtainer.ghidra2 (no Dockerfile in the repository; CentOS chain) and the-server ships a prebuilt x86-64 observer binary; the manual studies x86-64 system call traces | x86_64 only: stops at start with the message | not run | not run |
| symkeylab | as-is | firefox |  | built; started 1/1; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| sys-log | as-is | base |  | built; started 1/1; systemd skipped (cgroup v2 host); stopped; gradelab error (a boolean goal with no results) | not run | not run |
| tcpip | as-is | firefox network network2 wireshark2 |  | built; started 4/4; systemd running; 2 container(s) skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| telnetlab | as-is | base network | first test case | built; started 2/2; systemd skipped (cgroup v2 host); started by hand: server: rsyslogd xinetd sshd; lab steps done; stopped; graded, goals met 3/3 | built; started (services started by hand); lab steps; stopped; graded Y/Y/Y | built; started 2/2; systemd skipped (cgroup v2 host); started by hand: server: rsyslogd xinetd sshd; lab steps done; stopped; graded, goals met 3/3 (native x86_64, this branch) |
| users | as-is | centos.xtra | CentOS 7 base chain builds for arm64 from this branch | built; started 1/1; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | built; started 1/1; systemd not running; shell in each container; stopped; gradelab ran | not run |
| vpnlab | as-is | network |  | built; started 3/3; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| vpnlab2 | as-is | network |  | built; started 4/4; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| webtrack | as-is | firefox lamp.xtra | CentOS 7 base chain builds for arm64 from this branch | built; started 2/2; systemd skipped (cgroup v2 host); stopped; graded, goals met 1/1 | not run | not run |
| wireshark-intro | as-is | wireshark2 | first test case (Wireshark GUI) | built; started 1/1; systemd running; lab steps done; stopped; graded, goals met 1/1 | built; started; Wireshark GUI and tshark step; stopped; graded Y (arm64 grader) | built; started 1/1; systemd running; lab steps done; stopped; graded, goals met 1/1 (native x86_64, this branch) |
| xforge | as-is | firefox lamp.xtra network | CentOS 7 base chain builds for arm64 from this branch | built; started 4/4; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
| xsite | small-change | firefox java lamp.xtra | attacker ships a prebuilt x86-64 echoserv (source and Makefile present): rebuild it; vuln-site needs the CentOS/LAMP chain; the lab builds and starts on arm64, the prebuilt program was not exercised | built; started 3/3; systemd skipped (cgroup v2 host); stopped; graded (empty table: no lab steps) | not run | not run |
