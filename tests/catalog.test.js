import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {curate} from '../public/curation.js';

// The checked-in dataset is part of the product, not a disposable fixture.
// Reject broken joins, phantom venues or undated/unsourced prices in CI.
const catalog=JSON.parse(readFileSync(new URL('../public/catalog.json',import.meta.url),'utf8'));

test('catalog has unique named venue IDs and valid coordinates',()=>{
  const ids=new Set();
  assert.ok(catalog.venues.length>0);
  for(const venue of catalog.venues){
    assert.ok(venue.id&&venue.name&&venue.source,JSON.stringify(venue));
    assert.ok(!ids.has(venue.id),'duplicate venue ID: '+venue.id);
    ids.add(venue.id);
    assert.ok(Number.isFinite(venue.lat)&&Number.isFinite(venue.lon),'missing coordinates: '+venue.id);
    assert.ok(venue.lat>31&&venue.lat<33&&venue.lon>34&&venue.lon<36,'outside coastal Israel: '+venue.id);
  }
});

test('catalog offers join to a real venue and retain price provenance',()=>{
  const ids=new Set(catalog.venues.map(v=>v.id));
  assert.ok(catalog.offers.length>0);
  for(const offer of catalog.offers){
    assert.ok(ids.has(offer.venueId),'orphan offer: '+offer.venueId);
    assert.ok(offer.name&&offer.category&&offer.source&&offer.channel,'missing offer evidence: '+offer.name);
    assert.ok(Number.isFinite(offer.price)&&offer.price>0,'invalid price: '+offer.name);
    assert.match(offer.checked,/^20\d\d-\d\d-\d\d$/,'missing ISO observation date: '+offer.name);
    assert.ok(offer.checked>='2025-07-01','price precedes cutoff: '+offer.name);
  }
});

test('real catalog remains curatable and does not mutate source rows',()=>{
  const before=catalog.offers.length;
  const output=curate(catalog.offers,catalog.venues);
  assert.ok(output.offers.length>0 && output.offers.length<=before);
  assert.equal(catalog.offers.length,before);
  assert.ok(output.offers.every(r=>r.kind==='food'||r.kind==='coffee'||r.kind==='alcohol'));
  const venueIds=new Set(catalog.venues.map(v=>v.id));
  assert.ok(output.offers.every(r=>venueIds.has(r.venueId)));
});
