#g++ mypty2.cpp -o capinout -static-libstdc++ -static-libgcc
#
# The amd64 executable is named capinout.  Executables for other architectures carry 
# the machine name, e.g., capinout.aarch64, and the framework gives each container 
# the one it can run (see CopyLabBin in labutils.py).
#
machine=`uname -m`
out=capinout
if [ "$machine" != "x86_64" ]; then
    out=capinout.$machine
fi
g++ mypty2.cpp -o $out -static
strip $out
cp $out ../../scripts/labtainer-student/lab_sys/usr/sbin/
#
# When a cross compiler is present on an x86_64 system (apt install g++-aarch64-linux-gnu),
# also build the arm64 executable so that a distribution serves both architectures.
#
if [ "$machine" = "x86_64" ] && command -v aarch64-linux-gnu-g++ >/dev/null 2>&1; then
    aarch64-linux-gnu-g++ mypty2.cpp -o capinout.aarch64 -static
    aarch64-linux-gnu-strip capinout.aarch64
    cp capinout.aarch64 ../../scripts/labtainer-student/lab_sys/usr/sbin/
fi
