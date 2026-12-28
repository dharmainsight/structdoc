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

const absoluteSpace = new Function(source + '\nreturn absoluteSpace;')();

test('absolute coordinates are rooted, signed and independent of index links', () => {
  const ids = ['a','b','c','d','isolated'];
  const triples = [['a','b',0],['b','c',1],['c','d',2]];
  const points = absoluteSpace(ids, triples);
  assert.equal(points.size, ids.length);
  for (const [a,b,k] of triples) {
    assert.ok(points.get(a)[k] < points.get(b)[k]);
  }
  assert.deepEqual(points.get('b'), [0,0,0]);
  assert.deepEqual(points,absoluteSpace(ids,[...triples,['d','a',3]]));
  assert.deepEqual(absoluteSpace(['solo'],[]).get('solo'), [0,0,0]);
});

test('cycles remain distinct and preserve the direction of outgoing edges', () => {
  const ids = [0,1,2,3,4];
  const links = [[0,1,1],[1,2,1],[2,0,1],[1,3,1],[3,4,0],[4,3,0]];
  const points = absoluteSpace(ids,links);
  assert.equal(new Set([...points.values()].map(p => p.join(','))).size,ids.length);
  assert.ok(Math.hypot(...points.get(1)) < Math.hypot(...points.get(3)));
  assert.ok(points.get(1)[1] < points.get(3)[1]);
});

test('an overview keeps every point fixed across selections and filters', () => {
  const draw = new Function(source + '\nreturn drawOverview;')();
  const links = [[0,1,0],[1,2,1],[2,3,2],[0,3,3]];
  const world = absoluteSpace([0,1,2,3,4],links);
  const ctx = {measureText: () => ({width: 12})};
  for (const key of ['save','restore','beginPath','rect','clip','moveTo','lineTo',
    'stroke','setLineDash','strokeText','fillText','arc','fill']) ctx[key] = () => {};
  const view = {
    width:390, top:90, bottom:510, zoom:1, yaw:0, pitch:0, colors:[],
    roles:[['因','果'],['親','子'],['主','客']], label:String
  };
  function positions(selected,enabled) {
    const {hits} = draw(ctx,world,links,{...view,selected,enabled});
    assert.equal(hits.length,world.size);
    return new Map(hits.map(({n,x,y}) => [n,[x,y]]));
  }
  assert.deepEqual(positions(0,[true,true,true,true]),positions(2,[false,true,false,false]));
});

test('shared children and descendants lie farther out than every parent', () => {
  const ids = ['leaf','child','left','right','root','other'];
  const links = [['child','leaf',1],['left','child',1],['right','child',1],
    ['root','left',1],['other','right',1],['left','root',0],['leaf','right',2]];
  const points = absoluteSpace(ids,links);
  for (const [a,b,k] of links) {
    assert.ok(points.get(a)[k] < points.get(b)[k]);
    if (k === 1) assert.ok(Math.hypot(...points.get(a)) < Math.hypot(...points.get(b)));
  }
});

test('without hierarchy the centroid stays at the origin', () => {
  const points = absoluteSpace([0,1,2],[[0,1,0],[2,1,2]]);
  for (const k of [0,1,2]) {
    const sum = [...points.values()].reduce((total,p) => total + p[k], 0);
    assert.ok(Math.abs(sum) < 1e-9);
  }
});
