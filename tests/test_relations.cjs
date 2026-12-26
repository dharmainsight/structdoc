const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../structdoc/relations.js'), 'utf8');
const relationSpace = new Function(source + '\nreturn relationSpace;')();

test('each of the four dimensions contributes independently', () => {
  const edges = [['a','b',0],['a','b',1],['b','a',2],['a','b',3]];
  const all = [true,true,true,true];
  const space = relationSpace('a', edges, all);
  assert.deepEqual(space.points.get('b'), [1,1,-1,1]);
  assert.deepEqual(relationSpace('b', edges, all).points.get('a'), [-1,-1,1,1]);
  assert.ok(space.indexed.has('b'));
  assert.deepEqual(relationSpace('a', edges, [false,true,false,false]).points.get('b'), [0,1,0,0]);
});

test('a reciprocal pair keeps a distinct position and leaves parent and child visible', () => {
  const space = relationSpace('a', [['a','b',0],['b','a',0],['c','a',1],['a','d',1]], [true,true,true,true]);
  assert.deepEqual(space.arrange(['c','d','b'], [0,Math.PI/2,-Math.PI/2]), ['b','d','c']);
  assert.deepEqual(space.arrange([], []), []);
});
