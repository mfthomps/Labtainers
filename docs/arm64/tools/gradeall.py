#!/usr/bin/env python3
# gradeall.py <arch>: run gradelab over the .lab files that labrun.py saved in $RUN_DIR/lab-<arch>
# and record, in $RUN_DIR/grades-<arch>.jsonl, whether it produced a grade table (graded) and
# the goals with a value in the student's row (goals_met of goals).  On a grader error the end of
# logs/grader.log is recorded too.
# gradelab uses labtainer.grader on amd64 and labtainer.grader2 elsewhere (HostArch.graderName).
import glob, json, os, subprocess, sys, shutil
W=os.environ['LABTAINER_DIR']; S=os.environ.get('RUN_DIR', os.getcwd()); arch=sys.argv[1]
env=dict(os.environ, LABTAINER_DIR=W, DISPLAY=os.environ.get('DISPLAY', ':0'), PATH='./bin:'+os.environ['PATH'])
if arch=='arm64': env['DOCKER_DEFAULT_PLATFORM']='linux/arm64'
done=set()
try: done={json.loads(l)['lab'] for l in open('%s/grades-%s.jsonl'%(S,arch))}
except Exception: pass
def sh(c,t=600):
    try: return subprocess.run(c,shell=True,cwd=W+'/scripts/labtainer-instructor',env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=t).stdout.decode(errors='replace')
    except subprocess.TimeoutExpired: return 'TIMEOUT'
if True:
    for f in sorted(glob.glob('%s/lab-%s/*.lab'%(S,arch))):
        lab=os.path.basename(f)[:-4].split('.')[-1]
        if lab in done: continue
        x=os.path.expanduser('~/labtainer_xfer/%s'%lab); os.makedirs(x,exist_ok=True)
        for g in glob.glob(x+'/*.lab'):
            if 'walkthrough' not in g: os.remove(g)
        shutil.copy(f,x)
        sh('docker rm -f %s-igrader'%lab)
        o=sh('timeout -k 10 420 ./bin/gradelab %s'%lab, 460)
        ia=sh("docker inspect -f '{{.Image}}' %s-igrader | xargs docker image inspect -f '{{.Architecture}}'"%lab).strip()
        sh('docker rm -f %s-igrader'%lab)
        ls=o.split('\n'); rows=[]; names=[]; cells=[]
        for i,l in enumerate(ls):
            if l.startswith('====') and i>0 and i+1<len(ls) and '|' in ls[i+1]:
                names=[c.strip() for c in ls[i-1].split('|')[1:-1]]; rows=[ls[i+1]]
                cells=[c.strip() for c in ls[i+1].split('|')[1:-1]]; break
        ok=len(rows)>0 and 'Error occurred' not in o and 'Traceback' not in o
        met=[n for n,c in zip(names,cells) if c not in ('', '0')]
        j={'lab':lab,'graded':ok,'grader_arch':ia,'goals':len(names),'goals_met':len(met),'met':met,'row':rows[0] if rows else '', 'tail':o[-600:] if not ok else ''}
        if not ok:
            try: j['grader_log']=open(W+'/logs/grader.log',errors='replace').read()[-2500:]
            except Exception as e: j['grader_log']=str(e)
        open('%s/grades-%s.jsonl'%(S,arch),'a').write(json.dumps(j)+'\n')
print(open('%s/grades-%s.jsonl'%(S,arch)).read().count('"graded": true'), 'graded ok')
