// Non-destructive representative menu selection and comparable peer benchmarks.
export function curate(raw, venues) {
  const norm = s => String(s||'').toLowerCase().normalize('NFKD').replace(/\p{M}/gu,'').replace(/[’‘]/g,"'").replace(/\s+/g,' ').trim();
  const group = (rows, key) => {const m=new Map();for(const r of rows){const k=key(r);if(!m.has(k))m.set(k,[]);m.get(k).push(r)}return m};
  const median = a=>{const s=[...a].sort((x,y)=>x-y);return (s[Math.floor((s.length-1)/2)]+s[Math.floor(s.length/2)])/2};
  const mainCats = new Set(['Eggs & breakfast','Pancakes & waffles','Toast & tartines','Sandwiches','Chicken & wings','Salads','Fish','Burgers','Curry','Pasta','Schnitzel','Soup','Pizza','Seafood','Tacos & burritos','Mains','Noodles & ramen','Steak & beef','Crêpes','Hummus','Falafel','Hot dogs & sausages','Vegetable dishes','Shawarma','Kebabs & skewers','Fish & chips','Plant-based dishes','Sushi','Bagels','Dumplings & rolls','Sabich','Pork','Rice & risotto','Duck & goose','Meal deals','Khachapuri & Georgian breads']);
  const nonAlcohol=/\b(?:non[- ]?alcoholic|alcohol[- ]?free|zero alcohol|virgin|mocktail|0[.,]0|ginger beer|malt beer)\b/;
  const small=/\b(?:mini|small|half|quarter|slice|kids?'?|children'?s?|child|tasting|side portion|side salad|side dish|extra|supplement|add[- ]?on|addition|single bite|pizzetta)\b/;
  const condiment=/^(?:(?:a bottle of |house |spicy |homemade |extra )?(?:mayo(?:nnaise)?|ketchup|mustard|wasabi|aioli|tahini|tabasco|salsa|condiments?|sauces?|pizza sauce|dressing|syrup|butter|olives?|pickles?))(?:\s*(?:plate|sauce|dressing|dip|with .*|$))/;
  const snack=/^(?:onion rings|edamame|nachos\b|steamed rice|sticky rice|jasmine rice|basmati rice|yellow rice|arroz\b|fries|chips|potatoes|pita\b|wholewheat pita|bread\b|focaccia\b|fried almonds|hot pepper plate|seasoned olives|mixed olives|green beans|mozzarella$|gouda$|avocado$|corn bites|panda\b|pan con tomate|papitas|esquites|panecillos|verdes|frijoles|kugel$|torn potato|spicy plate|heart$|liver$|padr[oó]n$)/;
  const beverage=/\b(?:soda|pepsi|sprite|fanta|tonic water|mineral water|cola|milk carton|oat milk|soy milk|almond milk|smoothie|lemonade|kombucha|hot chocolate|fresh orange juice|cold brew)\b/;
  const genericMain=/\b(?:burger|sandwich|pasta|noodles?|ramen|risotto|biryani|couscous|moussaka|lasagn[ae]|stew|curry|shakshuka|schnitzel|shawarma|falafel|sabich|kebab|steak|fillet|whole fish|roasted chicken|grilled chicken|chicken breast|chicken thigh|lamb chops|bowl|platter|plate|pizza|quiche|omelet|omelette|tortilla|burrito|polenta|siniya|arayes|gnocchi|ravioli|dumplings|rice with|stir[- ]?fr(?:y|ied)|chicken with|beef with|fish with|patties|meatballs|roast beef|grilled beef|grilled fish|duck breast|pulled beef|brisket|ribs|salmon|entrec[oô]te)\b/;
  function classify(r) {
    const n=norm(r.name), v=norm(r.variant), t=n+' '+v, c=r.category;
    if(!Number.isFinite(r.price)||r.price<=0||r.channel==='Retail menu')return null;
    if(c==='Coffee'){
      if(/\b(?:cheesecake|cake|blend|beans|martini|chocolate|tea|juice|matcha|macha|tapioca|by the coffee|double|extra large|large)\b/.test(t))return null;
      if(/^(?:iced|ice|cold) coffee$/.test(n))return {...r,kind:'coffee',family:'Coffee',format:'Iced coffee'};
      if(/^(?:cappuccino(?: or americano)?|הפוך)$/.test(n))return {...r,kind:'coffee',family:'Coffee',format:'Cappuccino'};
      if(/^(?:espresso|אספרסו)$/.test(n))return {...r,kind:'coffee',family:'Coffee',format:'Espresso'};
      return null;
    }
    if(['Beer & cider','Wine','Cocktails','Spirits'].includes(c)){
      if(nonAlcohol.test(t)||/\b(?:wine and pralines|flight|bottle service|pitcher|jug|tasting|magnum)\b/.test(t))return null;
      let format='Standard';
      if(c==='Wine'){
        format=/\b(?:glass|100 ml|125 ml|150 ml|175 ml)\b/.test(t)?'Glass':/\b(?:bottle|750 ml|75 cl)\b/.test(t)?'Bottle':null;
        if(!format)return null;
      }else if(c==='Beer & cider'){
        format=/\b(?:500\s*ml|half litre|half liter|pint|0[.,]5\s*l)\b/.test(t)?'500 ml / pint':/\b(?:330\s*ml|0[.,]33\s*l|third litre)\b/.test(t)?'330 ml':/\bbottl(?:e|ed)\b/.test(t)?'Bottle (size unspecified)':'Size unspecified';
      }else if(c==='Spirits'){
        if(/\b(?:bottle|shot flight)\b/.test(t))return null;
        format=/\b(?:25\s*ml|shot)\b/.test(t)?'Shot':/\b(?:50\s*ml|double)\b/.test(t)?'Double':'Single / unspecified';
      }
      return {...r,kind:'alcohol',family:c,format};
    }
    if(!mainCats.has(c)||small.test(t)||condiment.test(n)||snack.test(n)||r.price<19)return null;
    const meal=c==='Meal deals'||/\b(?:combo|meal deal|lunch box|lunch deal|burger meal|dinner deal|(?:with|and) (?:fries|chips) and (?:a )?(?:drink|soft drink|soda)|(?:with|and) (?:a )?(?:soft drink|drink))\b/.test(t);
    if(!meal&&beverage.test(n))return null;
    if(/\b(?:without a main|per diner without|only sauce|without bun|per 100\s*g|per kilo|by weight|per piece|one piece|1 piece)\b/.test(t))return null;
    let family=c;
    if(c==='Meal deals'){
      if(/burger|zinger/.test(n))family='Burgers';
      else if(/pizza/.test(n))family='Pizza';
      else if(/sushi|roll and/.test(n))family='Sushi';
      else if(/burrito|taco/.test(n))family='Tacos & burritos';
      else if(/schnitzel/.test(n))family='Schnitzel';
      else if(/chicken|twister|boxmaster/.test(n))family='Chicken & wings';
      else if(/sandwich/.test(n))family='Sandwiches';
    }
    if(family==='Salads'&&(r.price<35||/\b(?:egg salad|tuna salad|coleslaw|papaya salad|corn salad|garden ensalada)\b/.test(n)&&r.price<45))return null;
    if(family==='Mains'&&(!genericMain.test(n)||r.price<35)&&!meal)return null;
    if(['Vegetable dishes','Plant-based dishes','Dumplings & rolls','Seafood','Kebabs & skewers','Rice & risotto','Duck & goose'].includes(family)&&!meal){
      if(r.price<48||/\b(?:pâté|pate|tempura|edamame|skewer|foie gras|carpaccio|ceviche|tartare|bruschetta)\b/.test(n)&&!/\b(?:plate|meal|with (?:rice|fries|chips|potatoes)|two sides)\b/.test(n))return null;
    }
    if(family==='Chicken & wings'&&/\b(?:wings|nuggets|bites)\b/.test(n)&&!meal&&!/\b(?:with (?:fries|chips|rice)|meal|platter)\b/.test(n))return null;
    if(family==='Burgers'&&/\b(?:slider|sliders|junior|kids|veggie patty|burger patty)\b/.test(t))return null;
    if(family==='Pizza'&&(/\b(?:slice|pizzetta|quarter|half|individual slice|pizza sauce)\b/.test(t)||r.price<30))return null;
    if(family==='Sushi'&&/\b(?:sashimi|nigiri|temaki|hand roll|maki 3|[1-5] pieces)\b/.test(t)&&!meal)return null;
    if(family==='Crêpes'&&!/\b(?:galette|savou?ry|ham|cheese|salmon|beef|egg|mushroom|chicken|spinach)\b/.test(n))return null;
    if(family==='Bagels'&&!/\b(?:with|salmon|cheese|egg|blt|avocado|tuna|chicken|beef|mozzarella|omelet)\b/.test(n))return null;
    if(family==='Hummus'&&r.price<25)return null;
    if(family==='Falafel'&&/\b(?:balls|pieces)\b/.test(n)&&!/\b(?:plate|pita|meal)\b/.test(n))return null;
    let format=meal?'Complete meal':'Main dish';
    if(family==='Pizza'){
      const size=t.match(/\b(\d{2})\s*cm\b/)?.[1];
      format+=(/\b(?:personal|individual)\b/.test(t)?' · Personal':/\b(?:family|large|whole tray)\b/.test(t)?' · Large / family':' · Whole, size unspecified')+(size?' · '+size+' cm':'');
    }else if(['Shawarma','Falafel','Sabich','Schnitzel','Kebabs & skewers'].includes(family)&&!meal){
      format=/\b(?:pita|laffa|baguette|challah|sandwich|wrap)\b/.test(t)?'Sandwich / wrap':/\b(?:plate|bowl|platter)\b/.test(t)?'Plate':'Main dish';
    }else if(family==='Burgers'&&!meal){
      format=/\b(?:double|triple)\b/.test(t)?'Double / triple burger':'Adult burger';
    }else if(family==='Sushi'&&!meal){
      format=/\b(?:platter|combo|combination|set)\b/.test(t)?'Combination':'Roll';
    }
    return {...r,category:family,kind:'food',family,format};
  }
  const classified=raw.map(classify).filter(Boolean);
  const identity=r=>[r.venueId,r.channel,r.family,r.format,norm(r.name),norm(r.variant)].join('\u001f');
  const dedup=[...group(classified,identity).values()].map(rs=>rs.sort((a,b)=>String(b.checked).localeCompare(String(a.checked))||a.price-b.price)[0]);
  const key=r=>[r.venueId,r.channel,r.family,r.format].join('\u001f');
  const selected=[];
  for(const rs of group(dedup,key).values()){
    const sorted=[...rs].sort((a,b)=>a.price-b.price||a.name.localeCompare(b.name));
    const first=sorted[0];
    let basic=first;
    if(first.family==='Pizza'&&!first.format.startsWith('Complete'))basic=sorted.find(r=>/\b(?:margherita|margarita|classic cheese)\b/.test(norm(r.name)))||first;
    if(first.family==='Burgers'&&!first.format.startsWith('Complete'))basic=sorted.find(r=>/^(?:classic |regular |basic |house )?(?:hamburger|beef burger|burger)(?:\b|$)/.test(norm(r.name)))||first;
    selected.push({...basic,selection:basic.kind==='coffee'?'Standard':basic.format.startsWith('Complete')?'Complete meal':'Basic'});
    if(first.kind!=='coffee'&&!first.format.startsWith('Complete')){
      const premium=[...sorted].reverse().find(r=>norm(r.name)!==norm(basic.name)&&r.price>basic.price);
      if(premium)selected.push({...premium,selection:'Premium'});
    }
  }
  const venueBy=new Map(venues.map(v=>[v.id,v]));
  // A peer benchmark uses one basic price per venue, same venue type, category, portion and exact channel.
  const comparable=selected.filter(r=>r.selection!=='Premium'&&r.channel==='Dine-in menu'&&venueBy.has(r.venueId)&&r.kind!=='alcohol');
  const benchmarkKey=r=>[venueBy.get(r.venueId).type,r.family,r.format].join('\u001f');
  const ratios=new Map();
  for(const rs of group(comparable,benchmarkKey).values()){
    if(new Set(rs.map(r=>r.venueId)).size<4)continue;
    // Sort once, then find each leave-one-out peer median in O(1).
    // Sorting every other venue's prices for every venue was quadratic.
    const sorted = [...rs].sort((a,b)=>a.price-b.price);
    const indexes = new Map(sorted.map((r,i)=>[r,i]));
    const count = sorted.length-1;
    for(const r of rs){
      const excluded = indexes.get(r);
      const at = k => sorted[k+(k>=excluded?1:0)].price;
      const peerMedian = (at(Math.floor((count-1)/2))+at(Math.floor(count/2)))/2;
      if(!ratios.has(r.venueId))ratios.set(r.venueId,[]);
      ratios.get(r.venueId).push(r.price/peerMedian);
    }
  }
  const ratings={};
  for(const [id,rs] of ratios){
    if(rs.length<2)continue;
    const ratio=median(rs);
    ratings[id]={label:ratio<.85?'Below similar venues':ratio>1.15?'Above similar venues':'Around similar venues',ratio,comparisons:rs.length};
  }
  return {offers:selected,ratings,eligible:classified.length};
}
