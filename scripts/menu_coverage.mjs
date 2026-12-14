// Report actual priced venue coverage; do not confuse menu rows with restaurants.
import {readFileSync} from 'node:fs';
import {curate} from '../public/curation.js';

const filename = process.argv[2] || 'public/catalog.json';
const catalog = JSON.parse(readFileSync(filename, 'utf8'));
const result = curate(catalog.offers, catalog.venues);
const ids = rows => new Set(rows.map(r=>r.venueId)).size;
const food = result.offers.filter(r=>r.kind==='food');
const all = result.offers;
const report = {
  listedVenues: catalog.venues.length,
  rawPricedVenues: ids(catalog.offers),
  rawMenuItems: catalog.offers.length,
  representativeItems: all.length,
  representativePricedVenues: ids(all),
  venuesWithRepresentativeFoodMains: ids(food),
  stillNeededToReach2000PricedMenus: Math.max(0, 2000-ids(food)),
  venueAffordabilityRatings: Object.keys(result.ratings).length,
};
console.log(JSON.stringify(report,null,2));
