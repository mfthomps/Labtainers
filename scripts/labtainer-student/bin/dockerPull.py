#!/opt/labtainer/venv/bin/python3
import docker
import json
import sys
def moveUp(rows):
    cmd = "\033[%dF" % rows
    sys.stdout.write(cmd)
def moveDown(rows):
    cmd = "\033[%dE" % rows
    sys.stdout.write(cmd)
def clearLine():
    cmd = "\033[2K"
    sys.stdout.write(cmd)
def hide():
    cmd = "\033[?25l"
    sys.stdout.write(cmd)
def show():
    cmd = "\033[?25h"
    sys.stdout.write(cmd)
def log(s, logger):
    if logger is not None:
        logger.debug(s)
 
def explainFailure(full_image_name, error, logger):
    ''' Report a failed pull, with the cause and what the user can do about it. '''
    error = str(error).strip()
    low = error.lower()
    if 'no space left' in low:
        advice = 'The disk is full.  Free some space and try again; "docker system df" shows how much Docker uses, \nand "docker image prune" removes images that are no longer used.'
    elif 'toomanyrequests' in low or 'rate limit' in low or 'too many requests' in low:
        advice = 'The registry limits how many images can be downloaded in a period of time, and that limit was reached. \nWait a while (the Docker Hub limit is counted over six hours) and try again.'
    elif 'not found' in low or 'manifest unknown' in low or 'access denied' in low or 'unauthorized' in low:
        advice = 'The image does not exist in the registry, or it requires a login.'
    else:
        advice = 'There may be a network problem.  Check the network connection and try again.'
    msg = 'Failed Docker pull of %s: %s\n%s' % (full_image_name, error, advice)
    print(msg)
    log(msg, logger)

def pull(full_image_name, logger=None):
    layers = []
    old_index = 0
    try:
        client = docker.from_env()
        pull_result = client.api.pull(full_image_name, stream=True, decode=True)
    except Exception as e:
        explainFailure(full_image_name, e, logger)
        return False
    try:
        return showProgress(full_image_name, pull_result, layers, old_index, logger)
    except Exception as e:
        ''' e.g., the connection was lost part way through '''
        show()
        explainFailure(full_image_name, e, logger)
        return False

def showProgress(full_image_name, pull_result, layers, old_index, logger):
    for line in pull_result:
        if 'error' in line:
            ''' The pull failed part way through, e.g., the disk filled up or the registry refused.
                These lines have no status, and were taken for success. '''
            show()
            explainFailure(full_image_name, line['error'], logger)
            return False
        if 'status' not in line:
            continue
        status = line['status']
        if status.startswith('Digest:') or status.startswith('Status:'):
            sys.stdout.write('%s\n' % status)
            continue
        if status.startswith('Already exists'):
            continue
        #elif status.startswith('Pulling'):
        #    continue
        #elif status.startswith('Wait'):
        #    continue
        if 'id' not in line:
            continue
        index = 0
        thisid = line['id']
        i = 0
        if thisid in layers:
            index = layers.index(thisid)+1
        # move the cursor
        if index > 0:
            diff = index - old_index
            if diff > 1:
                down = diff - 1
                moveDown(down)
            elif diff < 1:
                up = diff*-1 + 1
                moveUp(up)
            old_index = index 
        else:
            layers.append(thisid)
            diff = len(layers) - old_index
            if diff > 1:
                moveDown(diff)
            old_index = len(layers)
        clearLine()
        if status == 'Pull complete':
            sys.stdout.write('%s: %s\n' % (thisid, status))
        elif 'progress' in line:
            progress = line['progress']
            sys.stdout.write('%s: %s %s\n' % (thisid, status, progress))
        else:
            sys.stdout.write('%s: %s\n' % (thisid, status))
    
        #elif status.startswith('Pulling'):
        #    sys.stdout.write(status+'\n')
        #elif status.startswith('Waiting'):
        #    sys.stdout.write(status+'\n')
    show()
    return True
