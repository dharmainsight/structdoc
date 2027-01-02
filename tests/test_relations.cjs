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

const { axisProjection, defaultAxes, resolveAxes, separatePoints } =
  new Function(source + '\nreturn {axisProjection,defaultAxes,resolveAxes,separatePoints};')();

const {relationCatalog, relationStyles, filterKinds} =
  new Function(source + '\nreturn {relationCatalog,relationStyles,filterKinds};')();

test('file-defined keys, roles and symbols agree across editor and snapshot', () => {
  const fields = {label:'含意', roles:['前件','後件'], symbol:'⇒'};
  const custom = relationCatalog({implies:fields, 類似:{directed:false}});
  const editor = relationCatalog(new Map([
    ['implies',new Map(Object.entries(fields))], ['類似',new Map([['directed',false]])]
  ]));
  assert.deepEqual(editor, custom);
  assert.deepEqual(custom.keys.slice(4), ['implies','類似']);
  assert.deepEqual([...custom.undirected], [3,5]);
  const styles = relationStyles(custom, ['因果','親子','主客','索引'], []);
  assert.deepEqual(styles.roles[4], fields.roles);
  assert.equal(styles.names[4], fields.label);
  assert.equal(styles.marks[4], fields.symbol);
  assert.deepEqual([...filterKinds([4,4,5])], [4,5]);
  assert.deepEqual([...filterKinds([1])], [0,1,2,3]);
  for (const bad of [null, [], {index:fields}, {pair:fields}, {constructor:fields}, {'-key':fields},
    {x:{}}, {x:{roles:['a']}}, {x:{...fields,directed:false}}, {x:{...fields,symbol:''}},
    {x:{...fields,direction:'left'}}, {x:{directed:'false'}}]) assert.throws(()=>relationCatalog(bad));
  const axes = {...defaultAxes,x:'implies'};
  assert.throws(()=>resolveAxes(axes,new Map()));
  assert.throws(()=>resolveAxes({...axes,y:'-implies'},new Map(),custom));
  assert.throws(()=>resolveAxes({...axes,x:'含意'},new Map(),custom));
});

test('custom axes use directed order, undirected counts and signed local roles independently', () => {
  const catalog = relationCatalog({先行:{roles:['先','後']}, 類似:{directed:false}, 含意:{roles:['前件','後件']}});
  const ids = new Map(['A','B','C','D','E'].map(id=>[id,id]));
  const links = [['A','B',4],['B','C',4],['C','B',4],['C','D',4],
    ['B','A',5],['B','D',5],['D','B',6],['A','C',3]];
  const axes = {x:'先行',y:'類似',z:'-含意'};
  const view = axisProjection(axes,ids,links,catalog);
  const project = (edges,settings=axes) =>
    absoluteSpace([...ids.values()],edges,axisProjection(settings,ids,edges,catalog));
  const world = project(links);
  assert.deepEqual(world,project(links.slice(0,-1)));
  assert.deepEqual(world,project(links.map(([a,b,k])=>k===5?[b,a,k]:[a,b,k])));
  assert.equal(world.get('B')[0],world.get('C')[0]);
  assert.ok(world.get('A')[0] < world.get('B')[0] && world.get('C')[0] < world.get('D')[0]);
  assert.equal(world.get('B')[1]-world.get('E')[1],2);
  assert.ok(world.get('D')[2] > world.get('B')[2]);
  const reverse = project(links,{x:'-先行',y:'-類似',z:'含意'});
  for (const [id,point] of world) point.forEach((v,i)=>assert.ok(Math.abs(v+reverse.get(id)[i])<1e-9));
  for (let i=0;i<3;i++) assert.ok(Math.abs([...world.values()].reduce((s,p)=>s+p[i],0))<1e-9);
  const local = relationSpace('B',links,catalog.keys.map(()=>true),view);
  assert.equal(local.points.get('A')[0],-1);
  assert.equal(local.points.get('D')[1],-1);
  assert.equal(local.points.get('D')[2],1);
  assert.equal(local.indexed.size,0);
});

test('reordering and reversing axes transforms positions, preserving edge types and index highlights', () => {
  const keys = new Map([['A',0],['B',1],['C',2],['D',3]]);
  const ids = [...keys.values()];
  const links = [[0,1,0],[0,2,1],[3,0,2],[0,3,3]];
  const original = JSON.stringify(links);
  const base = absoluteSpace(ids,links);
  assert.deepEqual(absoluteSpace(ids,links,axisProjection(defaultAxes,keys,links)),base);
  const view = axisProjection({x:'-parent_part_of',y:'subject_object',z:'cause'},keys,links);
  const world = absoluteSpace(ids,links,view);
  for (const [id,[x,y,z]] of base) assert.deepEqual(world.get(id),[-y,z,x]);
  const local = relationSpace(0,links,[true,true,true,true],view);
  assert.equal(local.points.get(1)[2],1);
  assert.equal(local.points.get(2)[0],-1);
  assert.equal(local.points.get(3)[1],-1);
  assert.deepEqual([...local.indexed],[3]);
  const angles = [0];
  local.arrange([2],angles);
  assert.equal(Math.cos(angles[0]),-1);
  assert.equal(JSON.stringify(links),original);
});

test('node pairs use YAML keys, ignore index shortcuts and stay centered for disconnected components', () => {
  const ids = new Map([['始点',0],['中間',1],['終点',2],['別',3],['孤立',4]]);
  const links = [[1,0,1],[1,2,0],[2,1,2],[0,2,3],[3,0,3]];
  const config = {x:['始点','終点'], y:['別','中間'], z:'index'};
  function positions(edges, settings=config) {
    return absoluteSpace([...ids.values()],edges,axisProjection(settings,ids,edges));
  }
  const world = positions(links);
  const noIndex = positions(links.slice(0,3));
  const reversed = positions(links,{...config,x:['終点','始点'],z:'-index'});
  const swapped = positions(links.map(([a,b,k])=> k===3 ? [b,a,k] : [a,b,k]));
  assert.deepEqual(world,swapped);
  for (const [id,point] of world) {
    assert.ok(point.every(Number.isFinite));
    assert.deepEqual(point.slice(0,2),noIndex.get(id).slice(0,2));
    assert.ok(Math.abs(point[0]+reversed.get(id)[0])<1e-9);
    assert.ok(Math.abs(point[2]+reversed.get(id)[2])<1e-9);
  }
  for (let k=0;k<3;k++) assert.ok(Math.abs([...world.values()].reduce((s,p)=>s+p[k],0))<1e-9);
  assert.ok(world.get(0)[0] < world.get(1)[0] && world.get(1)[0] < world.get(2)[0]);
  assert.ok(world.get(3)[1] < world.get(4)[1] && world.get(4)[1] < world.get(1)[1]);
  assert.equal(world.get(0)[2]-world.get(4)[2],2);
});

test('invalid axes cannot silently replace the current configuration', () => {
  const ids = new Map([['a',0],['b',1]]);
  for (const axes of [
    null, {}, {...defaultAxes,w:'index'}, {...defaultAxes,x:'unknown'},
    {...defaultAxes,x:'-subject_object'}, {...defaultAxes,x:['a','a']},
    {...defaultAxes,x:['a','absent']}, {...defaultAxes,x:['a','b'],y:['b','a']},
  ]) assert.throws(()=>resolveAxes(axes,ids));
});

test('equal distances get distinct hit targets without changing the reported coordinates', () => {
  const points = new Map(Array.from({length:24},(_,i)=>[i,[150,200,0]]));
  separatePoints(points,320,60,400);
  assert.equal(new Set([...points.values()].map(p=>p.join(','))).size,points.size);
});
