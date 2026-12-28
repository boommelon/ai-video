import sys
from render import batch

if __name__ == '__main__':
    batch.recheck(sys.argv[1:], [('learn', 'sit')])
