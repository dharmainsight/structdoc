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

test('absolute coordinates are centered, signed and independent of index links', () => {
  const ids = ['a','b','c','d','isolated'];
  const triples = [['a','b',0],['b','c',1],['c','d',2]];
  const points = absoluteSpace(ids, triples);
  assert.equal(points.size, ids.length);
  for (const [a,b,k] of triples) {
    assert.ok(points.get(a)[k] < points.get(b)[k]);
    const sum = ids.reduce((total,id) => total + points.get(id)[k], 0);
    assert.ok(Math.abs(sum) < 1e-9);
  }
  assert.deepEqual(points,absoluteSpace(ids,[...triples,['d','a',3]]));
  assert.deepEqual(absoluteSpace(['solo'],[]).get('solo'), [0,0,0]);
});

test('cycles remain distinct and preserve the direction of outgoing edges', () => {
  const ids = [0,1,2,3,4];
  const links = [[0,1,1],[1,2,1],[2,0,1],[1,3,1],[3,4,0],[4,3,0]];
  const points = absoluteSpace(ids,links);
  assert.equal(new Set([...points.values()].map(p => p.join(','))).size,ids.length);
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

const groupLayout = new Function(source + '\nreturn groupLayout;')();

test('each group keeps only its children on the ring in clockwise order', () => {
  for (const group of ['七覚支','五根','五力']) {
    const seven = group === '七覚支';
    const children = seven
      ? ['念覚支','択法覚支','精進覚支','喜覚支','軽安覚支','定覚支','捨覚支']
      : ['信','精進','念','定','慧'].map(n => n + group[1]);
    const edges = children.map(n => [group,n,1]);
    if (seven) children.slice(1).forEach((n,i) => edges.push([children[i],n,0]));
    const peers = [...children].reverse().concat(seven ? ['親','主','因','果'] : ['親']);
    const {positions} = groupLayout(group,peers,edges,String,390,540);
    assert.equal(positions.size,peers.length);
    const radius = -positions.get(children[0])[1];
    children.forEach((n,i) => {
      const [x,y] = positions.get(n);
      const a = 2*Math.PI*i/children.length;
      assert.ok(Math.hypot(x-radius*Math.sin(a),y+radius*Math.cos(a)) < 1e-6);
    });
    assert.equal(groupLayout(group,peers.slice(1),edges,String,390,540),null);
  }
});

test('all twelve links fit in one line in causal order despite reciprocal arrows', () => {
  const names = ['十二因縁','無明','行','識','名色','六処','触','受','愛（渇愛）','取','有','生','老死'];
  const ids = names.slice(1).map((_,i) => i+1);
  const edges = [[4,3,0],...ids.map(n => [0,n,1]),...ids.slice(1).map(n => [n-1,n,0])];
  for (const [w,h] of [[390,510],[1024,600]]) {
    const {positions,radius} = groupLayout(0,ids.slice().reverse(),edges,i => names[i],w,h);
    const axis = w >= h ? 0 : 1;
    let last = -Infinity;
    for (const id of ids) {
      const p = positions.get(id);
      assert.equal(p[1-axis],positions.get(1)[1-axis]);
      assert.ok(p[axis]-last >= 2*radius+12);
      assert.ok(Math.abs(p[axis])+radius < Math.max(w,h)/2);
      last = p[axis];
    }
  }
});
