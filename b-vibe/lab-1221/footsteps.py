import json,sys
from sound import mix,finish
from render import frames,ids,names
class Script:
    def evaluate(self,prop):
        assert prop=='contact'
        return json.load(open('contacts.json'))
for k in sys.argv[1]:
    i=ids.index(k)
    mix(Script(),i,names[i],11)
    finish(names[i],330,30,frames[0])
