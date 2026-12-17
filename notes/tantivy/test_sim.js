// Control for the sketch: the occupied walk must return the same set as an all-pairs check.
const fs = require('fs');
const path = require('path');
const html = fs.readFileSync(path.join(__dirname, '../../rooms/tantivy/index.html'), 'utf8');
const source = html.match(/<script id="sim">([\s\S]*?)<\/script>/)[1];
const Sim = new Function('module', source + '\nreturn Sim;')({});
let cases = 0, worstOpened = 0, rejectedSomething = 0;
for (let seed = 1; seed <= 60; seed++) {
  const world = Sim.makeWorld(seed * 7919);
  for (let p = 1; p < world.index.length; p++) {
    if (world.index[p - 1].cell.zmax >= world.index[p].cell.zmin) throw new Error('directory not sorted and disjoint');
  }
  for (const preset of ['polygon', 'line', 'point']) {
    const query = Sim.makeQuery(preset);
    for (const D of [0.0, 0.01, 0.035, 0.06, 0.12, 0.3, 0.9]) {
      const run = Sim.walk(world, query, D);
      const ref = Sim.brute(world, query, D);
      const same = ref.size === run.matched.size && [...ref].every(g => run.matched.has(g));
      if (!same) throw new Error(`mismatch seed=${seed} preset=${preset} D=${D}: walk ${run.matched.size}, all-pairs ${ref.size}`);
      const last = run.steps[run.steps.length - 1].stats;
      // every stored position is either rejected inside some range or opened exactly once
      const covered = new Array(world.index.length).fill(0);
      for (const s of run.steps) if (s.decision !== 'split') for (let q = s.start; q < s.end; q++) covered[q]++;
      if (!covered.every(c => c === 1)) throw new Error('positions not partitioned by reject/open decisions');
      if (last.boundary_rejected_ranges > 0) rejectedSomething++;
      worstOpened = Math.max(worstOpened, last.stored_cells_opened / world.index.length);
      Sim.flood(world, query, Math.max(D, 0.01));
      cases++;
    }
  }
}
console.log(`ok: ${cases} cases agree with the all-pairs check; ${rejectedSomething} rejected at least one range; worst opened fraction ${worstOpened.toFixed(3)}`);
const w = Sim.makeWorld(68), q = Sim.makeQuery('polygon'), r = Sim.walk(w, q, 0.06), f = Sim.flood(w, q, 0.06);
const s = r.steps[r.steps.length - 1].stats;
console.log('default scene:', { storedCells: w.index.length, storedEdges: w.edges.length, geoms: w.geoms.length, queryNodes: q.tree.nodes.length, queryCells: q.cells.length, steps: r.steps.length, settled: r.settled.size, matched: r.matched.size, stats: s, flood: { level: f.level, cells: f.cells.length, empty: f.empty, overlaps: f.overlaps } });
