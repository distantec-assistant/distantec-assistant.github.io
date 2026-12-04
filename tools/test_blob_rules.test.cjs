'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const rules = require('../nes/blob-man/rules.js');

test('only drops that reach the cup change its fill, within gauge bounds', () => {
  const x = rules.lanes[1];
  assert.equal(rules.land(3, x, x, 0, 0), 4);
  assert.equal(rules.land(3, x, x, 1, 0), 2);
  assert.equal(rules.land(3, x, rules.lanes[0], 0, 0), 3);
  assert.equal(rules.land(0, x, x, 1, 0), 0);
  assert.equal(rules.land(rules.full, x, x, 0, 0), rules.full);
});

test('stations have playable drop sequences and the mixer changes colour at four', () => {
  assert.equal(rules.stages.length, 6);
  assert.equal(rules.targetAt(3, 3), rules.stages[3].ink);
  assert.notEqual(rules.targetAt(3, 4), rules.targetAt(3, 3));
  assert.equal(rules.targetAt(2, 4), rules.targetAt(2, 3));
  rules.stages.forEach((stage, i) => {
    const target = rules.targetAt(i, 0);
    const drops = Array.from({length: 100}, (_, n) => rules.drop(n, target, i));
    assert.ok(drops.every(d => rules.lanes.includes(d.origin) &&
      rules.lanes.includes(d.x) && d.duration > 0), stage.name);
    assert.ok(drops.filter(d => d.color === target).length >= rules.full, stage.name);
  });
});

test('stage saves round-trip and ignore invalid or repeated stations', () => {
  const read = rules.readMarks(JSON.stringify({v: 1, done: [3, 1, 3, -1, 9, '4']}));
  assert.deepEqual(read, [1, 3]);
  assert.deepEqual(rules.merge(read, [0, 1], 2), [0, 1, 2, 3]);
  assert.deepEqual(rules.readMarks('{broken'), []);
});
