#!/opt/labtainer/venv/bin/python3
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

'''
Stop a given Labtainers lab.  If no arguments are given, then all running
labs will be stopped.
'''

import sys
import os
import labutils
import logging
import LabtainerLogging
import CurrentLab
import argparse
import subprocess

# Usage: stop.py <labname>
# Arguments:
#    <labname> - the lab to stop
def mainXX():
    parser = argparse.ArgumentParser(description='Stop a Labtainers lab.  If no arguments are provided, then all labs are stopped.')
    parser.add_argument('lab', nargs='?', default='all')
    args = parser.parse_args()
    
    labname = args.lab
    lablist = []
    if labname != 'all':
        labutils.logger = LabtainerLogging.LabtainerLogging("labtainer.log", labname, "../../config/labtainer.config")
        lablist.append(labname)
    else:
        labutils.logger = LabtainerLogging.LabtainerLogging("labtainer.log", labname, "../../config/labtainer.config")
        lablist = labutils.GetListRunningLab()

    for labname in lablist:
        labutils.logger.info("Begin logging stop.py for %s lab" % labname)
        # Pass 'False' to ignore_stop_error (i.e., do not ignore error)
        labtainer_dir = os.getenv('LABTAINER_DIR')
        #lab_path = os.path.join(os.path.abspath('../../labs'), labname)
        lab_path = os.path.join(labtainer_dir,'labs', labname)
        has_running_containers, running_containers_list = labutils.GetRunningContainersList()
        if has_running_containers:
            has_lab_role, labnamelist = labutils.GetRunningLabNames(running_containers_list)
            if has_lab_role:
                if labname not in labnamelist:
                    labutils.logger.error("No lab named %s in currently running labs!" % labname)
                    sys.exit(1)
            else:
                labutils.logger.error("Student is not running any labs")
                sys.exit(1)
        else:
            labutils.logger.error("No labs are running.")
            sys.exit(1)
        current_lab = CurrentLab.CurrentLab()
        clone_count = current_lab.get('clone_count')        
        servers = current_lab.get('servers')        
        labutils.StopLab(lab_path, False, servers=servers, clone_count=clone_count)
        current_lab.clear()

    return 0
def stoppedLabs(names):
    ''' given the names of containers that exist but are not running, name the labs they belong to '''
    retval = []
    for name in names:
        name = name.strip()
        if name.endswith('.student'):
            lab = name.split('.')[0]
            if lab not in retval:
                retval.append(lab)
    return retval

def stoppedLabAdvice(lab, current_lab_name):
    '''
    No lab is running.  If the containers of a lab exist but are stopped (the computer was
    restarted or shut down while the lab ran, or Docker was restarted), the student's work is
    still in them, but no results archive was made.  Say how to get one.
    '''
    cmd = ['docker', 'ps', '-a', '--filter', 'status=exited', '--filter', 'status=created', '--format', '{{.Names}}']
    try:
        ps = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        output = ps.communicate()
    except OSError:
        return
    labs = stoppedLabs(output[0].decode('utf-8', 'replace').splitlines())
    if lab != 'all':
        labs = [l for l in labs if l == lab]
    elif current_lab_name in labs:
        labs = [current_lab_name]
    for l in labs:
        print('The containers of the lab %s exist but are stopped, e.g., because the computer was restarted.' % l)
        print('Work done in that lab is still in them.  To collect the results, start the lab again')
        print('with "labtainer %s", and then stop it.' % l)
        labutils.logger.debug('lab %s has stopped containers' % l)

def main():
    parser = argparse.ArgumentParser(description='Stop a Labtainers lab.  If no arguments are provided, then all labs are stopped.')
    parser.add_argument('lab', nargs='?', default='all')
    args = parser.parse_args()
    labutils.logger = LabtainerLogging.LabtainerLogging("labtainer.log", 'stop.py', "../../config/labtainer.config")
    labutils.logger.debug('stop.py %s' % args.lab)
    lablist = labutils.GetListRunningLab()
    current_lab = CurrentLab.CurrentLab()
    clone_count = current_lab.get('clone_count')        
    servers = current_lab.get('servers')        
    current_lab_name = current_lab.get('lab_name')        
    labtainer_dir = os.getenv('LABTAINER_DIR')
    if len(lablist) == 0:
        print('No labs are running.')
        labutils.logger.debug('No labs are running.')
        stoppedLabAdvice(args.lab, current_lab_name)
    else:
        if args.lab == 'all':
            for lab in lablist:
                #lab_path = os.path.join(os.path.abspath('../../labs'), lab)
                lab_path = os.path.join(labtainer_dir,'labs', lab)
                if current_lab_name is not None and lab != current_lab_name:
                    labutils.StopLab(lab_path, False)
                    print('Stopped lab %s, but was not current lab %s.  Servers and clones may not have stopped' % (lab, current_lab_name))
                    labutils.logger.debug('Stopped lab %s, but was not current lab.  Servers and clones may not have stopped')
                else:
                    labutils.StopLab(lab_path, False, servers=servers, clone_count=clone_count)
                    current_lab.clear()
        else:
            if args.lab in lablist: 
                #lab_path = os.path.join(os.path.abspath('../../labs'), args.lab)
                lab_path = os.path.join(labtainer_dir,'labs', args.lab)
                if args.lab == current_lab_name:
                    labutils.StopLab(lab_path, False, servers=servers, clone_count=clone_count)
                    current_lab.clear()
                else:
                    labutils.StopLab(lab_path, False)
                    print('Stopped lab %s, but was not current lab.  Servers and clones may not have stopped' % args.lab)
                    labutils.logger.debug('Stopped lab %s, but was not current lab.  Servers and clones may not have stopped' % args.lab)
            else:
                print('Lab %s is not runnning, however %s is running.' % (args.lab, lablist[0]))
                labutils.logger.debug('Lab %s is not runnning, however %s is running.' % (args.lab, lablist[0]))

    return 0

if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        ''' ctrl-C.  Say where that leaves the lab instead of printing a stack trace. '''
        print('\n\nStopping the lab was interrupted, and the results archive may not have been written.')
        print('To collect your work: start the lab again with "labtainer <lab>", then stop it and let it finish.')
        sys.stdout.flush()
        os._exit(130)

