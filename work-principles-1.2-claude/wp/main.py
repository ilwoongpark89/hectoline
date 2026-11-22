"""The commands of the operator, then the commands of the author side.

    wp open WORK --order FILE --kind KIND [--reference COMMAND] [--ref DIR]
            [--box CONTAINER --workdir DIR] [--free] [-- COMMAND...]
                        bind the order, serve the work, run COMMAND behind the wall.
                        With no COMMAND: `claude`, told to run `wp order` first
    wp page WORK        print the page of the state
    wp result WORK      print the two results of the tip

KIND is code, document, research or operations. `--ref DIR` is kept with the
order: a run of the reference finds it at $WP_REF. `--free` runs COMMAND with
no wall: each change is then marked on the page.
"""
import os
import shlex
import shutil
import subprocess
import sys
import time

from . import client, keep as keeps, order, page, relay, result, serve, wall

ROOT = os.environ.get('WP_KEEPER') or os.path.expanduser('~/keeper-1.2-claude')
FIRST = 'Run `wp order` in your shell. It prints your order as the author of a work. Follow it to the end.'
BIN = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), 'bin')


def keeper(work):
    return keeps.Keep(os.path.join(ROOT, os.path.basename(os.path.realpath(work))))


def bind(work, text, kind, reference=None, ref=None, container=None, workdir=None):
    """Open the keeper of a work: the operator fixes the order, the reference, the room. Once."""
    keep = keeper(work)
    conf = {'work': os.path.realpath(work), 'reference': reference}
    if container:
        conf.update(container=container, workdir=workdir or '/app')
    for key, name, read in (('reviewer', 'WP_REVIEWER', shlex.split), ('minutes', 'WP_MINUTES', float),
                            ('hide', 'WP_HIDE', shlex.split), ('reference_seconds', 'WP_REFERENCE_SECONDS', float)):
        if os.environ.get(name):
            conf[key] = read(os.environ[name])
    new = not os.path.exists(keep.canon)
    keep.create(conf, order.bind(os.path.basename(keep.root), text, kind, reference))
    if new and ref:
        shutil.copytree(ref, keep.ref)
    return keep


def session(keep, command, free=False, feed=None, seconds=None, **popen):
    """Serve the work. Run `command` as its author, with `feed` as its input. Returns its exit when each look
    ended, or 'limit' when it ran past `seconds`."""
    conf, server = keep.conf(), serve.Server(keep)
    env = {'WP_SOCK': server.listen(), 'PATH': BIN + ':' + os.environ.get('PATH', '')}
    sockets, box = [env['WP_SOCK']], None
    if conf.get('container'):
        box = relay.Bridge(conf['container'], conf['workdir'], keep.sock + '.box')
        env.update(WP_BOX=box.listen(), WP_GIT='wp x git')
        sockets.append(box.path)
    work = conf['work']
    tmp = os.path.join('/private/tmp', 'wp12-%d' % os.getuid(), 't', '%s-%d' % (os.path.basename(keep.jail), os.getpid()))
    if feed is not None:
        popen.update(stdin=subprocess.PIPE, start_new_session=True)
    try:
        if free:
            p = subprocess.Popen(command, cwd=work, env=dict(os.environ, **env), **popen)
        else:
            p = wall.start(command, cwd=work, write=[work, wall.agent_folder(work)], tmp=tmp, sockets=sockets,
                           env=env, hide=conf.get('hide', ()), **popen)
        try:
            p.communicate(feed, timeout=seconds)
            code = p.returncode
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, 9)
            code = 'limit'
        while not server.idle():
            time.sleep(1)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        server.close()
        if box:
            box.close()
    return code


def run_open(args):
    command = args[args.index('--') + 1:] if '--' in args else ['claude', FIRST]
    args = args[:args.index('--')] if '--' in args else args
    opts = {}
    for flag in ('--order', '--kind', '--reference', '--ref', '--box', '--workdir'):
        args, opts[flag[2:]] = client._flag(args, flag)
    free = '--free' in args
    work = [a for a in args if a != '--free']
    if len(work) != 1 or not opts['order'] or not opts['kind']:
        sys.exit(__doc__)
    with open(opts['order'], encoding='utf-8') as f:
        keep = bind(work[0], f.read(), opts['kind'], opts['reference'], opts['ref'], opts['box'], opts['workdir'])
    return session(keep, command, free)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    name, args = (argv[0], argv[1:]) if argv else ('', [])
    if name == 'open' and args:
        return run_open(args)
    if name in ('page', 'result') and args and 'WP_SOCK' not in os.environ:
        keep = keeper(args[0])
        print(page.render(keep) if name == 'page' else result.line(result.of(keep, keep.tip())))
        return 0
    if name == 'x':
        return relay.x(args)
    if name in client.COMMANDS:
        return client.COMMANDS[name](args)
    print(__doc__ + '\n    wp ' + ' | '.join(client.COMMANDS) + ' | x     the author side, behind the wall')
    return 2
