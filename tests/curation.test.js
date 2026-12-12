import test from 'node:test';
import assert from 'node:assert/strict';
import {curate} from '../public/curation.js';

const venue = (id, type='Restaurant') => ({id,type,name:id});
const offer = (name, category, price, extra={}) => ({
  venueId: 'v1', name, category, price, variant:'',
  channel:'Dine-in menu', checked:'2026-12-01', ...extra
});
const pick = rows => curate(rows, [venue('v1')]).offers;

test('excludes sides, condiments, pizza slices, soda and non-alcoholic beer', () => {
  const rows = [
    offer('Small Salad','Salads',16), offer('Pizza sauce','Pizza',1.5),
    offer('Mayo','Extras',1), offer('Pizza slice','Pizza',14),
    offer('Coke','Soft drinks',10), offer('Non-Alcoholic Malt Beer','Beer & cider',19),
    offer('Full Caesar Salad','Salads',65), offer('Margherita Pizza','Pizza',64)
  ];
  assert.deepEqual(new Set(pick(rows).map(row=>row.name)),new Set(['Full Caesar Salad','Margherita Pizza']));
});

test('selects one basic and one premium per category and complete meal', () => {
  const rows = [
    offer('Margherita Pizza','Pizza',64), offer('Truffle Pizza','Pizza',80),
    offer('Four Cheese Pizza','Pizza',76), offer('Classic Burger','Burgers',50),
    offer('Truffle Burger','Burgers',78), offer('Burger Meal','Meal deals',75)
  ];
  const result = pick(rows);
  assert.equal(result.filter(row=>row.category==='Pizza').length,2);
  assert.equal(result.find(row=>row.name==='Margherita Pizza')?.selection,'Basic');
  assert.equal(result.find(row=>row.name==='Truffle Pizza')?.selection,'Premium');
  assert.equal(result.find(row=>row.name==='Burger Meal')?.selection,'Complete meal');
});

test('preserves source channel and date, without equating delivery to dine-in', () => {
  const rows = [
    offer('Classic Burger','Burgers',50,{channel:'Dine-in menu',source:'https://example.org/dine'}),
    offer('Classic Burger','Burgers',62,{channel:'Delivery menu',source:'https://example.org/delivery'})
  ];
  const result=pick(rows);
  assert.equal(result.length,2);
  assert.deepEqual(new Set(result.map(row=>row.channel)),new Set(['Dine-in menu','Delivery menu']));
  assert.ok(result.every(row=>row.checked==='2026-12-01'&&row.source.startsWith('https://')));
});

test('keeps only cappuccino, single espresso and iced coffee', () => {
  const rows = [
    offer('Cappuccino','Coffee',14),offer('Cappuccino','Coffee',18,{variant:'large'}),
    offer('Espresso','Coffee',10), offer('Double Espresso','Coffee',13),
    offer('Iced coffee','Coffee',20),offer('Iced herbal tea','Coffee',16),
    offer('Coffee cheesecake','Coffee',40)
  ];
  const result=pick(rows);
  assert.deepEqual(new Set(result.map(r=>r.format)),new Set(['Cappuccino','Espresso','Iced coffee']));
  assert.equal(result.length,3);
});

test('price ratings need multiple categories and four comparable peers', () => {
  const venues=Array.from({length:5},(_,i)=>venue('v'+i));
  const rows=venues.flatMap((v,i)=>[
    offer('Classic Burger','Burgers',i===0?40:60,{venueId:v.id}),
    offer('Margherita Pizza','Pizza',i===0?45:75,{venueId:v.id})
  ]);
  const result=curate(rows,venues);
  assert.equal(result.ratings.v0.label,'Below similar venues');
  assert.equal(result.ratings.v0.comparisons,2);
  assert.equal(curate(rows.filter(r=>r.category==='Burgers'),venues).ratings.v0,undefined);
});
