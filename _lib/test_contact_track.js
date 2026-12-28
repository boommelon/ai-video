const assert = require('node:assert/strict');
const {gap, contacts} = require('./contact_track');
assert.equal(gap([2,4], [0,1], [4,1]), 3);
assert.equal(gap([3,4], [6,0], [6,1]), Math.hypot(3,3));
assert.equal(gap([3,4,12], [0,0,0]), 13);
assert.throws(() => gap([1,2], [0,0,0]));
assert.throws(() => gap([1,2], [NaN,0]));
const track = [3,1,0,1.5,2.1,1,1].map((d,f) => ({f:60+f,d}));
const measure = samples => contacts(samples, s => s.d, 1, 2);
assert.deepEqual(measure(track).runs, [
  {frame:61, endExclusive:64, ordinal:0}, {frame:65, endExclusive:67, ordinal:1}
]);
assert.equal(measure(track.map(s=>({...s,d:s.d+3}))).runs.length, 0);
assert.throws(() => measure([track[0],track[2]]));
assert.throws(() => measure([{f:0,d:NaN}]));
assert.throws(() => measure([]));
