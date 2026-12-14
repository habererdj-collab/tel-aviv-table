import { curate } from './curation.js';
const $ = id => document.getElementById(id);
let uploadKey = '';
async function configureUploads() {
  // Static previews and deployments without an admin key must not show an
  // upload action that cannot securely save data.
  try {
    const response = await fetch('app-config.json', {cache:'no-store'});
    if (!response.ok) return;
    const config = await response.json();
    $('upload-open').hidden = !config.uploadsEnabled;
  } catch {
    $('upload-open').hidden = true;
  }
}
const normalize = value => value.toLowerCase().normalize('NFKD').replace(/\p{M}/gu, '').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
const currency = new Intl.NumberFormat('en-IL', {style:'currency',currency:'ILS',maximumFractionDigits:2,minimumFractionDigits:0});
const money = value => currency.format(value);
const escape = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
// Approximate city-wide map start; not a municipal boundary check.
const area = [[34.735,32.020],[34.855,32.155]];
let preset = $('area').value;
let origin = preset.split(',').map(Number);
let locationWatch = null;
let locationMarker;
let locationGeneration = 0;
let mode = 'offers';
let map, markers = [];
let venues, offers;
const resultPageSize = 100;
let visibleCount = resultPageSize;
const aliases = {
  burger:'burger burgers hamburger cheeseburger המבורגר בורגר',
  pizza:'pizza pizzas פיצה',
  coffee:'coffee קפה',
  espresso:'espresso אספרסו',
  cappuccino:'cappuccino קפוצינו הפוך',
  americano:'americano אמריקנו',
  latte:'latte לאטה',
  sandwich:'sandwich sandwiches toast כריך טוסט',
  salad:'salad salads סלט',
  dessert:'dessert desserts cakes sweets קינוח',
  cocktail:'cocktail cocktails קוקטייל קוקטיילים',
  beer:'beer beers בירה בירות',
  wine:'wine wines יין יינות',
};
function foodAliases(row) {
  const text = normalize(row.name+' '+row.category);
  return Object.values(aliases).filter(group=>group.split(' ').some(token=>text.split(' ').includes(token))).join(' ');
}
function mealFormats(row) {
  const title = normalize([row.name, row.variant].filter(Boolean).join(' '));
  const category = normalize(row.category);
  const platter = /\b(?:platters?|(?:sharing|mixed grill|sushi) (?:plates?|trays?))\b/.test(title)
    || /^(?:platters?|sharing platters?)$/.test(category);
  const combo = /\b(?:combos?|bundles?|(?:meal|lunch|dinner|breakfast) deals?|(?:with|and) (?:a )?(?:soft drink|fries and|chips and))\b/.test(title)
    || /^(?:combos?|meal deals?)$/.test(category);
  const meal = /\b(?:meals?|(?:lunch|dinner|brunch) (?:boxes|box|sets?|specials?|deals?)|(?:with|served with) (?:fries|chips|rice|two sides))\b/.test(title)
    || /^(?:meals?|family meals?|set menus?)$/.test(category);
  return [platter && 'platter', meal && 'meal', combo && 'combo'].filter(Boolean);
}
async function loadCatalog() {
  const response = await fetch('catalog.json');
  if (!response.ok) throw Error('Catalog could not load');
  const catalog = await response.json();
  venues = catalog.venues;
  const branches = new Map(venues.map(venue=>[venue.id,venue]));
  const curated = curate(catalog.offers.filter(row=>branches.has(row.venueId)), venues);
  offers = curated.offers.map(row=>({...row,formats:row.selection==='Complete meal' ? [...new Set([...mealFormats(row),'meal'])] : mealFormats(row),venue:branches.get(row.venueId)}));
  const uploads = Map.groupBy(catalog.uploads || [], row => row.venueId);
  for (const venue of venues) {
    venue.offerCount = 0;
    venue.priceRating = curated.ratings[venue.id];
    venue.uploads = uploads.get(venue.id) || [];
  }
  for (const row of offers) row.venue.offerCount++;
}
function attachmentData(file) {
  return new Promise((resolve,reject)=>{
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(',')[1]);
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

function distance(venue) {
  return Math.hypot((venue.lat-origin[0])*111.195, (venue.lon-origin[1])*111.195*Math.cos(origin[0]*Math.PI/180));
}
function link(url, text) {
  return '<a href="'+escape(url)+'" target="_blank" rel="noopener noreferrer">'+escape(text)+'</a>';
}
function render(more = false) {
  if (more !== true) visibleCount = resultPageSize;
  const tokens = normalize($('search').value).replace(/^(?:i want|show me|find me|find)\s+(?:an?\s+)?/, '').split(' ').filter(Boolean);
  const category = $('category').value;
  const channel = mode === 'offers' ? $('channel').value : '';
  const mealsOnly = mode === 'offers' && $('meal-format').getAttribute('aria-pressed') === 'true';
  const sort = $('sort').value;
  const candidates = mode === 'offers' ? offers : venues.map(venue => ({venue, name:venue.name, category:venue.type, source:venue.source}));
  const matches = keywords => tokens.every(token => keywords.includes(token));
  const filtered = candidates.filter(row => (!category || row.category === category) && (!channel || row.channel === channel) && (!mealsOnly || row.formats.length > 0));
  const query = tokens.join(' ');
  const isFoodQuery = Object.values(aliases).some(group => group.split(' ').includes(query));
  let results = mode === 'offers' ? filtered.filter(row => {
    if (isFoodQuery && row.category === 'Extras') return false;
    return matches(normalize([row.name,row.category,row.variant,row.aliases,row.format,row.selection,...row.formats,foodAliases(row),...(row.searchAliases || [])].filter(Boolean).join(' ')));
  }) : [];
  if (mode === 'venues' || (!results.length && !isFoodQuery)) {
    results = filtered.filter(row => matches(normalize([row.venue.name,row.venue.address,row.venue.he,...(row.venue.searchAliases || [])].filter(Boolean).join(' '))));
  }
  if (mode === 'offers') {
    const coffee = results.filter(row=>row.kind==='coffee');
    results = results.filter(row=>row.kind!=='coffee');
    const grouped = Map.groupBy(coffee,row=>row.venue.id);
    for (const rows of grouped.values()) {
      const sorted = [...rows].sort((a,b)=>a.price-b.price);
      const allCoffee = offers.filter(r=>r.kind==='coffee' && r.venueId===rows[0].venueId && (!channel || r.channel===channel));
      results.push({...sorted[0],name:'Coffee',coffeeRows:allCoffee,checked:rows.map(r=>r.checked).sort().at(-1)});
    }
  }
  const name = (a,b) => a.name.localeCompare(b.name);
  results.sort({
    distance:(a,b)=>distance(a.venue)-distance(b.venue)||name(a,b),
    price:(a,b)=>a.price-b.price||name(a,b),
    affordability:(a,b)=>(a.venue.priceRating?.ratio ?? Infinity)-(b.venue.priceRating?.ratio ?? Infinity)||name(a,b),
    recent:(a,b)=>String(b.checked||'').localeCompare(String(a.checked||''))||name(a,b),
    match:(a,b)=> Number(normalize(b.name).startsWith(tokens.join(' ')))-Number(normalize(a.name).startsWith(tokens.join(' ')))||name(a,b)
  }[sort]);
  $('count').textContent = mode === 'offers'
    ? results.length+' comparison results across '+new Set(results.map(row=>row.venue.id)).size+' places'
    : results.length+' places';
  $('more-results').hidden = results.length <= visibleCount;
  $('more-results').textContent = mode === 'offers' ? 'Show more prices' : 'Show more places';
  $('cards').innerHTML = results.slice(0, visibleCount).map(row => {
    const venue = row.venue;
    const price = mode === 'offers' && !row.coffeeRows ? '<span class="price">'+money(row.price)+'</span>' : '';
    const secondary = [mode==='offers' ? venue.name : venue.type,venue.address,distance(venue).toFixed(1)+' km'].filter(Boolean).join(' · ');
    const rating = venue.priceRating ? venue.priceRating.label+' · '+venue.priceRating.comparisons+' comparable dine-in prices' : 'Not enough comparable dine-in prices';
    const note = mode === 'offers' ? [row.selection,row.format,row.variant,row.channel,'Price observed '+row.checked,row.note].filter(Boolean).join(' · ') : (venue.offerCount ? venue.offerCount+' representative prices · '+rating : 'Prices pending');
    if (row.coffeeRows) {
      const lines = ['Cappuccino','Espresso','Iced coffee'].map(type=>{
        const entries=row.coffeeRows.filter(r=>r.format===type).sort((a,b)=>a.price-b.price);
        return '<div class="coffee-line"><strong>'+escape(type)+'</strong><div>'+ (entries.length?entries.map(r=>'<div>'+money(r.price)+' · '+escape(r.channel)+' · '+escape(r.checked)+' '+(r.source?link(r.source,'Menu'):'')+'</div>').join(''):'Not listed')+'</div></div>';
      }).join('');
      return '<article class="card"><div class="card-top"><div><h2>'+escape(venue.name)+'</h2><p>'+escape([venue.address,distance(venue).toFixed(1)+' km'].filter(Boolean).join(' · '))+'</p></div></div><div class="coffee-grid">'+lines+'</div><div class="detail"><button data-pin="'+escape(venue.id)+'">Locate</button></div></article>';
    }
    return '<article class="card"><div class="card-top"><div><h2 dir="auto">'+escape(row.name)+'</h2><p dir="auto">'+escape(secondary)+'</p></div>'+price+'</div><p>'+escape(note)+'</p><div class="detail">'+(row.source ? link(row.source,mode==='offers'?'View menu source':'View listing') : '')+(mode==='venues' ? venue.uploads.map((upload,index)=>link(upload.source,'Uploaded menu '+(index+1))).join('') : '')+'<button data-pin="'+escape(venue.id)+'">Locate</button></div></article>';
  }).join('') || '<p class="card">No matches. Try another dish, venue, or category.</p>';
  // Do not construct thousands of DOM markers on each filter keystroke.
  // Pins track the results currently rendered in the list.
  updatePins(results.slice(0, visibleCount));
}
function updatePins(results) {
  markers.forEach(marker => marker.remove());
  markers = [];
  if (!map) return;
  const grouped = Map.groupBy(results,row=>row.venue.id);
  for (const rows of grouped.values()) {
    const {venue} = rows[0];
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'pin';
    button.textContent = mode === 'offers' ? money(Math.min(...rows.map(row=>row.price))) : '●';
    button.setAttribute('aria-label',venue.name);
    const label = document.createElement('div');
    const title = document.createElement('strong');
    title.textContent = venue.name;
    label.append(title, document.createElement('br'), venue.address || venue.type);
    const popup = new maplibregl.Popup({offset:16}).setDOMContent(label);
    markers.push(new maplibregl.Marker({element:button}).setLngLat([venue.lon,venue.lat]).setPopup(popup).addTo(map));
  }
}
function switchTab(next, category = '') {
  mode = next;
  $('offers-tab').setAttribute('aria-pressed', mode === 'offers');
  $('venues-tab').setAttribute('aria-pressed', mode === 'venues');
  $('sort').options[0].disabled = mode !== 'offers';
  $('sort').options[3].disabled = mode !== 'offers';
  $('sort').querySelector('[value=affordability]').disabled = mode !== 'venues';
  if ($('sort').selectedOptions[0].disabled) $('sort').value = 'distance';
  if (mode === 'offers') $('sort').value = 'price';
  else $('sort').value = 'affordability';
  $('channel-filter').hidden = mode !== 'offers';
  $('meal-format').hidden = mode !== 'offers';
  const channels = [...new Set(offers.map(row=>row.channel))].sort();
  const selectedChannel = $('channel').value;
  $('channel').replaceChildren(new Option('All price sources',''), ...channels.map(value=>new Option(value,value)));
  if (channels.includes(selectedChannel)) $('channel').value = selectedChannel;
  const categories = new Set(mode==='offers' ? offers.map(row=>row.category) : venues.map(venue=>venue.type));
  $('category').replaceChildren(new Option('All categories',''), ...[...categories].sort().map(value=>new Option(value,value)));
  if (categories.has(category)) $('category').value = category;
  render();
}
function stopLocation(message) {
  locationGeneration++;
  if (locationWatch !== null) navigator.geolocation.clearWatch(locationWatch);
  locationWatch = null;
  locationMarker?.remove();
  locationMarker = undefined;
  $('locate').textContent = 'Use my location';
  $('locate').setAttribute('aria-pressed', 'false');
  $('location-tab').hidden = true;
  $('location-status').textContent = message;
  $('area').value = preset;
  origin = preset.split(',').map(Number);
  render();
}
try {
  await Promise.all([loadCatalog(), configureUploads()]);
  try {
    map = new maplibregl.Map({container:'map',style:'https://tiles.openfreemap.org/styles/liberty',bounds:area,fitBoundsOptions:{padding:25}});
    map.addControl(new maplibregl.NavigationControl({showCompass:false}), 'top-right');
    map.on('load', () => {
      // Prefer English and Latin-script labels on the OpenFreeMap basemap.
      for (const layer of map.getStyle().layers) {
        const field = layer.layout?.['text-field'];
        if (layer.type !== 'symbol' || !JSON.stringify(field || '').includes('name:nonlatin')) continue;
        map.setLayoutProperty(layer.id, 'text-field', [
          'coalesce', ['get', 'name_en'], ['get', 'name:en'], ['get', 'name:latin'],
          ['case', ['has', 'name:nonlatin'], '', ['coalesce', ['get', 'name'], '']]
        ]);
      }
    });
    map.on('error', () => {
      if (!map.isStyleLoaded()) $('map').setAttribute('aria-label','Map tiles are temporarily unavailable');
    });
  } catch {
    map = undefined;
    $('map').textContent = 'Interactive map unavailable. Use Locate to open a place on OpenStreetMap.';
  }
  $('search-form').addEventListener('submit', event=>event.preventDefault());
  $('search').addEventListener('input',()=>{
    if (mode !== 'offers') switchTab('offers');
    else { $('category').value = ''; render(); }
  });
  document.querySelector('.quick-search').addEventListener('click',event=>{
    const {query, category} = event.target.dataset;
    if (!query && !category) return;
    $('search').value = query || '';
    switchTab('offers', category);
  });
  for (const id of ['category','channel','sort']) $(id).addEventListener('change',render);
  const mealToggle = $('meal-format');
  mealToggle.addEventListener('click', () => {
    const active = mealToggle.getAttribute('aria-pressed') !== 'true';
    mealToggle.setAttribute('aria-pressed', String(active));
    mealToggle.querySelector('span').textContent = active ? 'On' : 'Off';
    render();
  });
  $('area').addEventListener('change', () => {
    preset = $('area').value;
    stopLocation('');
  });
  $('locate').addEventListener('click', () => {
    if (locationWatch !== null) {
      stopLocation('Distances are based on your selected landmark.');
      return;
    }
    const status = $('location-status');
    const tab = $('location-tab');
    tab.hidden = true;
    const policy = document.permissionsPolicy || document.featurePolicy;
    if (window !== window.top && policy?.allowsFeature('geolocation') === false) {
      status.textContent = 'This embedded view blocks location access.';
      tab.href = window.location.href;
      tab.hidden = false;
      return;
    }
    if (!window.isSecureContext || !navigator.geolocation) {
      status.textContent = 'Live location requires a supported browser and a secure connection. You can choose a landmark.';
      return;
    }
    status.textContent = 'Waiting for your location…';
    $('locate').textContent = 'Stop live location';
    $('locate').setAttribute('aria-pressed', 'true');
    const generation = ++locationGeneration;
    let firstFix = true;
    locationWatch = navigator.geolocation.watchPosition(({coords}) => {
      if (generation !== locationGeneration) return;
      origin = [coords.latitude, coords.longitude];
      $('area').value = '';
      status.textContent = 'Live location is on. Distances update as you move.';
      if (map) {
        if (!locationMarker) {
          const dot = document.createElement('div');
          dot.className = 'location-dot';
          dot.setAttribute('role', 'img');
          dot.setAttribute('aria-label', 'Your location');
          locationMarker = new maplibregl.Marker({element:dot}).setLngLat([origin[1], origin[0]]).addTo(map);
        } else {
          locationMarker.setLngLat([origin[1], origin[0]]);
        }
        const [[west, south], [east, north]] = area;
        if (firstFix && origin[0] >= south && origin[0] <= north && origin[1] >= west && origin[1] <= east) {
          map.panTo([origin[1], origin[0]]);
        }
      }
      render(!firstFix);
      firstFix = false;
    }, error => {
      if (generation !== locationGeneration) return;
      if (error.code !== 1 && !firstFix) {
        status.textContent = 'Location signal lost. Showing distances from your last position.';
        return;
      }
      const message = error.code === 1
        ? 'Location access was denied. Allow it in your browser settings and try again, or choose a landmark.'
        : 'Your position could not be found. Try again or choose a landmark.';
      stopLocation(message);
      if (error.code === 1 && window !== window.top) {
        tab.href = window.location.href;
        tab.hidden = false;
      }
    }, {timeout:15000, maximumAge:5000});
  });
  $('more-results').addEventListener('click',()=>{visibleCount+=resultPageSize;render(true);});
  $('offers-tab').addEventListener('click',()=>switchTab('offers'));
  $('venues-tab').addEventListener('click',()=>switchTab('venues'));
  $('cards').addEventListener('click',event=>{
    const id = event.target.dataset.pin;
    if (!id) return;
    const venue=venues.find(item=>item.id===id);
    if (!map) { window.open('https://www.openstreetmap.org/?mlat='+venue.lat+'&mlon='+venue.lon+'#map=18/'+venue.lat+'/'+venue.lon,'_blank','noopener');return; }
    $('map').scrollIntoView({block:'nearest'});
    map.flyTo({center:[venue.lon,venue.lat],zoom:16});
  });
  $('upload-venue').replaceChildren(new Option('Choose a place',''), ...[...venues].sort((a,b)=>a.name.localeCompare(b.name)).map(venue=>new Option([venue.name,venue.address].filter(Boolean).join(' · '),venue.id)));
  $('upload-open').addEventListener('click',()=>{
    uploadKey = window.prompt('Enter the administrator menu-upload key:') || '';
    if (uploadKey) $('upload-dialog').showModal();
  });
  $('upload-close').addEventListener('click',()=>$('upload-dialog').close());
  $('upload-form').addEventListener('submit',async event=>{
    event.preventDefault();
    const file = $('upload-file').files[0];
    const status = $('upload-status');
    if (file.size > 5 * 1024 * 1024) { status.textContent = 'Choose a file up to 5 MB.'; return; }
    $('upload-submit').disabled = true;
    status.textContent = 'Saving menu…';
    try {
      const channel = $('upload-channel').value;
      const rows = $('upload-rows').value.split(/\r?\n/).filter(line=>line.trim()).map(line=>{
        const [name,category,price,variant] = line.split(';').map(value=>value.trim());
        if (!name || !category || !price) throw Error('Use name; category; price; portion on each line.');
        return {name,category,price,variant,channel};
      });
      const response = await fetch('menus',{method:'POST',headers:{'Content-Type':'application/json','X-Upload-Key':uploadKey},body:JSON.stringify({
        venueId:$('upload-venue').value,attachment:await attachmentData(file),offers:rows
      })});
      const data = await response.json();
      if (!response.ok) throw Error(data.error);
      await loadCatalog();
      switchTab(mode);
      event.target.reset();
      status.textContent = 'Menu saved. '+data.items+' price entries added.';
    } catch (error) {
      status.textContent = error.message;
    } finally {
      $('upload-submit').disabled = false;
    }
  });
  switchTab('offers');
} catch (error) {
  $('count').textContent = 'The menu catalog could not load. Refresh to retry.';
  console.error(error);
}
