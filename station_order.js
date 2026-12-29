// Shared with the Kindle Touch WebKit. Sort indices, never the playback table.
function stationOrder(storageKey) {
  var history = {};
  try { history = JSON.parse(localStorage.getItem(storageKey)) || {}; } catch (e) {}

  function count(name) {
    var item = history[':' + name];
    return item ? item.count : 0;
  }

  function played(name, stamp) {
    if (!name || !stamp) return;
    var key = ':' + name, item = history[key];
    if (item && item.stamp === stamp) return;
    history[key] = {count: count(name) + 1, stamp: stamp};
    try { localStorage.setItem(storageKey, JSON.stringify(history)); } catch (e) {}
  }

  var stars = [], starKey = storageKey + 'Stars';
  try {
    var saved = JSON.parse(localStorage.getItem(starKey));
    if (Array.isArray(saved)) stars = saved;
  } catch (e) {}

  function starred(name) { return stars.indexOf(name) >= 0; }
  function toggleStar(name) {
    var pos = stars.indexOf(name);
    if (pos < 0) stars.push(name);
    else stars.splice(pos, 1);
    try { localStorage.setItem(starKey, JSON.stringify(stars)); } catch (e) {}
  }

  // Keep playback stable even when listening counts change during a session.
  function queue(names) {
    var first = [], rest = [], i;
    for (i = 0; i < names.length; i++) {
      (starred(names[i]) ? first : rest).push(i);
    }
    first.sort(function(a,b){return stars.indexOf(names[a])-stars.indexOf(names[b]);});
    return first.concat(rest);
  }
  function step(names, index, delta) {
    var list = queue(names);
    return list[(list.indexOf(index) + delta + list.length) % list.length];
  }
  function initial(names, fallback) {
    var first = queue(names)[0];
    return starred(names[first]) ? first : fallback;
  }

  function rank(names) {
    var order = [], frequent = [], i;
    for (i = 0; i < names.length; i++) order.push(i);
    order.sort(function (a, b) {
      return count(names[b]) - count(names[a]) || a - b;
    });
    for (i = 0; i < order.length && i < 6; i++) {
      if (count(names[order[i]])) frequent.push(order[i]);
    }
    var favorites = [], others = [], list = queue(names);
    for (i = 0; i < list.length; i++) {
      if (starred(names[list[i]])) favorites.push(list[i]);
      if (!starred(names[order[i]])) others.push(order[i]);
    }
    return {order: favorites.concat(others), frequent: frequent, favorites: favorites};
  }

  return {played: played, rank: rank, starred: starred, toggleStar: toggleStar, step: step, initial: initial};
}
