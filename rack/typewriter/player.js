// Browser stand-in for kindle_app/radio.sh: same commands, same answers, real stations.
(function () {
  var sound = new Audio(), now = null, retries = 0, again = 0, ends = 0, stations = STATIONS, store = put;
  sound.preload = 'none';
  function report(state) { radioStatus(state, now.station, now.stamp); readRadio(); }
  function quiet() { clearTimeout(again); sound.pause(); sound.removeAttribute('src'); sound.load(); }
  function working() {
    var d = new Date(), t = d.getHours() * 60 + d.getMinutes(), day = d.getDay();
    return day > 0 && day < 6 && (t >= 480 && t < 720 || t >= 810 && t < 1050);
  }
  function connect() {
    clearTimeout(again);
    // Segmented stations go through gui.py, which joins them into one stream.
    var url = stations[now.station];
    sound.src = /[.]m3u8/.test(url) ? '/radio/' + now.station : url;
    var play = sound.play();
    if (play) play.catch(function (e) { if (e.name === 'NotAllowedError') lost(); });
  }
  function lost() {
    if (!now || now.act !== 'play' || again) return;
    if (++retries > 3) { quiet(); report('failed'); now = null; return; }
    report('retry');
    again = setTimeout(function () { again = 0; if (now) connect(); }, 2000);
  }
  sound.onplaying = function () { if (now) { retries = 0; report(now.act !== 'play' ? 'testing' : now.level ? 'playing' : 'muted'); } };
  sound.onerror = function () { if (now && sound.getAttribute('src')) now.act === 'play' ? lost() : finish(); };
  sound.onended = function () { if (now) now.act === 'play' ? lost() : finish(); };
  function finish() { quiet(); report('stopped'); now = null; }
  function limit(timer) { ends = /^[1-4]$/.test(timer) ? +new Date() + timer * 3600000 : 0; now.timer = timer; }
  function command(text) {
    var p = text.split(','), act = p[0], stamp = +p[3], timer = p[4] || '';
    if (act === 'play' && now && now.act === 'play' && now.stamp === stamp) {
      now.level = +p[2]; sound.volume = now.level / 100;
      if (timer !== now.timer) limit(timer);
      if (!sound.paused) report(now.level ? 'playing' : 'muted');
      return check();
    }
    again = clearTimeout(again) || 0; retries = 0; quiet();
    now = { act: act, station: +p[1], level: +p[2], stamp: stamp, timer: '' };
    sound.volume = now.level / 100;
    if (act === 'play' && stations[now.station]) {
      limit(timer); report('connecting');
      if (timer === 'work' && !working()) check(); else connect();
    } else if (act === 'test' || act === 'birds' || act === 'insects') {
      sound.src = act + '.mp3'; sound.play();
    } else finish();
  }
  function check() {
    if (!now || now.act !== 'play') return;
    if (ends && +new Date() > ends) return finish();
    if (now.timer === 'work' && !working()) { if (!now.waiting) { now.waiting = true; quiet(); report('waiting'); } }
    else if (now.waiting) { now.waiting = false; report('connecting'); connect(); }
  }
  setInterval(check, 5000);
  put = function (key, value) { store(key, value); if (key === 'radio') command('' + value); };
  // The computer has no Kindle battery: show it charging in the dock.
  function device() { var t = +new Date() / 1000; battery(100, 1, t); wifiStatus(navigator.onLine ? 3 : -1, t); }
  readBattery = readWifi = device; device(); setInterval(device, 30000);
})();
