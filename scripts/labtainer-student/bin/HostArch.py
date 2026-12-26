'''
This software was created by United States Government employees at 
The Center for Cybersecurity and Cyber Operations (C3O) 
at the Naval Postgraduate School NPS.  Please note that within the 
United States, copyright protection is not available for any works 
created  by United States Government employees, pursuant to Title 17 
United States Code Section 105.   This software is in the public 
domain and is not subject to copyright. 
Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions
are met:
  1. Redistributions of source code must retain the above copyright
     notice, this list of conditions and the following disclaimer.
  2. Redistributions in binary form must reproduce the above copyright
     notice, this list of conditions and the following disclaimer in the
     documentation and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE AUTHOR ``AS IS'' AND ANY EXPRESS OR
IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED.  IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY DIRECT,
INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
(INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION)
HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT,
STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN
ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
POSSIBILITY OF SUCH DAMAGE.
'''
import os
import platform
import subprocess
'''
Name the processor architecture of the images that Docker will run on this
computer, using Docker's own naming (amd64, arm64).  This is the architecture
of the host unless the standard DOCKER_DEFAULT_PLATFORM environment variable 
names another platform (e.g., linux/arm64 run under emulation).
'''
arch_map = {'x86_64':'amd64', 'amd64':'amd64', 'aarch64':'arm64', 'arm64':'arm64'}
def dockerArch():
    platform_env = os.getenv('DOCKER_DEFAULT_PLATFORM')
    if platform_env is not None and len(platform_env.strip()) > 0:
        parts = platform_env.strip().split('/')
        machine = parts[1] if len(parts) > 1 else parts[0]
    else:
        machine = platform.machine()
    machine = machine.lower()
    if machine in arch_map:
        return arch_map[machine]
    return machine

def imageArch(image):
    ''' architecture of a local image, or None if there is no such local image '''
    cmd = ['docker', 'inspect', '-f', '{{.Architecture}}', '--type', 'image', image]
    ps = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    output = ps.communicate()
    arch = output[0].decode('utf-8').strip()
    if ps.returncode != 0 or len(arch) == 0:
        return None
    return arch

def capinoutName():
    ''' name of the capinout executable for the architecture, see tool-src/capinout/mkit.sh '''
    arch = dockerArch()
    if arch == 'amd64':
        return 'capinout'
    elif arch == 'arm64':
        return 'capinout.aarch64'
    return 'capinout.%s' % arch

def x86OnlyReason(labname, config_dir='../../config'):
    ''' If the lab is listed in config/x86-only-labs.txt, return the reason given there.
        Returns None for other labs. '''
    path = os.path.join(config_dir, 'x86-only-labs.txt')
    if not os.path.isfile(path):
        return None
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if len(line) == 0 or line.startswith('#') or ':' not in line:
                continue
            lab, reason = line.split(':', 1)
            if lab.strip() == labname:
                return reason.strip()
    return None

def graderName():
    ''' Name of the grader image.  The grader for architectures other than amd64 is built
        from Dockerfile.labtainer.grader2 and carries that name. '''
    if dockerArch() == 'amd64':
        return 'labtainer.grader'
    return 'labtainer.grader2'
