(() => {
  const q = (id) => document.getElementById(id);
  const add = (parent, tag, text) => {
    const el = document.createElement(tag);
    parent.append(el);
    if (text != null) el.textContent = text;
    return el;
  };
  const time = (t) =>
    Math.floor(t / 60) + ":" + (t % 60).toFixed(3).padStart(6, "0");
  const mapped = (d, t, reverse = false) => {
    for (const [a, b, c, e] of d.spans) {
      if (reverse ? c <= t && t < e : a <= t && t < b)
        return reverse
          ? a + ((t - c) * (b - a)) / (e - c)
          : c + ((t - a) * (e - c)) / (b - a);
    }
    return null;
  };
  const easing = (t) => {
    t = Math.min(1, Math.max(0, t));
    return t * t * (3 - 2 * t);
  };
  const snapshot = !!document.querySelector('meta[name="frameflow-snapshot"]');
  const modified = Object.create(null);
  let pendingEdits = false;
  window.addEventListener("beforeunload", (e) => {
    if (pendingEdits) {
      e.preventDefault();
      e.returnValue = true;
    }
  });
  let action = null,
    other = null;
  function track(container, d, primary = false) {
    container.replaceChildren();
    const p = add(container, d.video ? "video" : "audio");
    p.src = d.url;
    p.playsInline = true;
    p.dataset.name = d.version;
    p.dataset.sha = d.sha;
    if (!primary) p.dataset.skipNotes = "";
    p.onplay = () =>
      document.querySelectorAll("video,audio").forEach((v) => {
        if (v !== p) v.pause();
      });
    p.onerror = () =>
      (q("warning").textContent =
        "找不到本版媒体，或浏览器不支持该格式。请检查本机引用。");
    const cfg = d.layout;
    const canvas = d.video ? add(container, "canvas") : null;
    p.hidden = d.video;
    if (!d.video) {
      p.controls = true;
      return p;
    }
    p._reviewSurface = canvas;
    const [w, h] = cfg.size;
    canvas.width = w;
    canvas.height = h;
    const g = canvas.getContext("2d");
    let view = null;
    let insert = null;
    function paint(source, x, y, width, height, cover, focus, z = 1) {
      const iw = source.videoWidth || source.naturalWidth,
        ih = source.videoHeight || source.naturalHeight;
      if (!iw || !ih) return;
      const scale = (cover ? Math.max : Math.min)(width / iw, height / ih) * z;
      const sw = iw * scale,
        sh = ih * scale;
      const offset = (a, b, r) =>
        a <= b ? (b - a) / 2 : Math.max(b - a, Math.min(0, b / 2 - r * a));
      const ox = x + offset(sw, width, focus[0]),
        oy = y + offset(sh, height, focus[1]);
      g.save();
      g.beginPath();
      g.rect(x, y, width, height);
      g.clip();
      g.drawImage(source, ox, oy, sw, sh);
      g.restore();
      return { ox, oy, sw, sh };
    }
    function draw() {
      if (p.readyState < 2) return;
      const t = p.currentTime,
        s = d.actions.find((x) => x.start <= t && t < x.end);
      const u = s ? easing((t - s.start) / (s.hit - s.start)) : 0,
        v = s ? easing((t - s.hit) / (s.end - s.hit)) : 0;
      const z = s ? 1 + (s.zoom - 1) * Math.min(1, u * 1.6, 2 * (1 - v)) : 1;
      g.fillStyle = "#112624";
      g.fillRect(0, 0, w, h);
      const layer = s && s.clip;
      if (layer && Array.isArray(layer)) {
        const [a, k, b] = layer;
        const want =
          t < s.hit
            ? a + ((k - a) * (t - s.start)) / (s.hit - s.start)
            : k + ((b - k) * (t - s.hit)) / (s.end - s.hit);
        if (
          insert.readyState >= 1 &&
          !insert.seeking &&
          Math.abs(insert.currentTime - want) > 0.5 / cfg.fps
        )
          insert.currentTime = want;
      }
      const target = s && s.zoom > 1 ? s.target : cfg.focus;
      view = paint(
        layer ? insert : p,
        0,
        0,
        w,
        h,
        !layer && cfg.fit === "cover",
        target,
        z,
      );
      if (layer && cfg.pip) {
        const [x, y, a, b] = cfg.pip;
        paint(p, x * w, y * h, a * w, b * h, true, cfg.focus);
      }
      if (s && view) {
        const { ox, oy, sw, sh } = view;
        const [a, b] = s.origin,
          [x, y] = s.target;
        const px = ox + (a + (x - a) * u) * sw,
          py = oy + (b + (y - b) * u - 4 * s.bend * u * (1 - u)) * sh;
        const r = Math.min(w, h) / 36;
        if (["click", "drag"].includes(s.kind)) {
          g.fillStyle = "white";
          g.strokeStyle = "#13292c";
          g.lineJoin = "round";
          g.lineWidth = r * 0.16;
          g.beginPath();
          g.moveTo(px, py);
          g.lineTo(px + r * 0.35, py + 1.48 * r);
          g.lineTo(px + r * 0.69, py + 0.92 * r);
          g.lineTo(px + 1.3 * r, py + 0.74 * r);
          g.closePath();
          g.fill();
          g.stroke();
        }
        if (
          ["click", "drag", "focus"].includes(s.kind) &&
          Math.abs(t - s.hit) < 0.32
        ) {
          g.beginPath();
          g.arc(
            ox + x * sw,
            oy + y * sh,
            r * (1 + Math.abs(t - s.hit) * 4),
            0,
            2 * Math.PI,
          );
          g.strokeStyle = "#ffbd44";
          g.lineWidth = r * 0.19;
          g.stroke();
        }
        if (s.label) {
          const label =
            s.kind === "type"
              ? Array.from(s.label)
                  .slice(0, Math.ceil(u * Array.from(s.label).length))
                  .join("")
              : s.label;
          caption(label, w * 0.5, h * 0.12, "#f4c565");
        }
      }
      if (cfg.subtitle) {
        const cue = d.cues.find((c) => c.at <= t && t < c.end);
        if (cue)
          caption(
            cue.zh,
            cfg.caption_pos[0] * w,
            cfg.caption_pos[1] * h,
            "white",
          );
      }
    }
    function caption(text, x, y, color) {
      if (!text) return;
      const fs = Math.max(12, Math.round(Math.min(w, h) * 0.047));
      g.font = "600 " + fs + "px system-ui";
      g.textAlign = "center";
      g.textBaseline = "middle";
      const size = Math.min(w * 0.9, g.measureText(text).width);
      g.fillStyle = "#0c1d20dc";
      g.fillRect(x - size / 2 - 9, y - 0.76 * fs, size + 18, 1.52 * fs);
      g.fillStyle = color;
      g.fillText(text, x, y, w * 0.9);
    }
    if (d.insert) {
      insert = document.createElement(cfg.still ? "img" : "video");
      insert.onloadeddata = insert.onload = insert.onseeked = draw;
      insert.onerror = () =>
        (q("warning").textContent = "插入素材未载入，请检查格式与引用");
      insert.src = d.insert;
      if (!cfg.still) insert.muted = true;
    }
    p.repaint = draw;
    p.onloadeddata = p.onseeked = draw;
    p.addEventListener("play", () => {
      function step() {
        if (!p.paused) {
          draw();
          requestAnimationFrame(step);
        }
      }
      step();
    });
    canvas.onclick = (e) => {
      if (
        snapshot ||
        !primary ||
        !action ||
        !view ||
        p.currentTime < action.start ||
        p.currentTime >= action.end
      ) {
        toggle(p);
        return;
      }
      const b = canvas.getBoundingClientRect(),
        sc = Math.min(b.width / w, b.height / h);
      const x =
        ((e.clientX - b.left - (b.width - w * sc) / 2) / sc - view.ox) /
        view.sw;
      const y =
        ((e.clientY - b.top - (b.height - h * sc) / 2) / sc - view.oy) /
        view.sh;
      if (Math.min(x, y) >= 0 && Math.max(x, y) <= 1) change("target", [x, y]);
    };
    return p;
  }
  const toggle = (p) =>
    p.paused
      ? p
          .play()
          .catch(
            () => (q("warning").textContent = "请检查媒体格式及浏览器播放权限"),
          )
      : p.pause();
  document.title = document.querySelector("h1").textContent = review.title;
  q("version").textContent = current.version;
  q("comment").textContent = current.message;
  if (snapshot) {
    for (const id of ["note", "zoom", "bend", "patch", "restore"])
      q(id).disabled = true;
    q("comment").textContent = "历史快照 · 只读";
    q("tuning").textContent = "历史版本不能修改。请回到当前工作台继续。";
    const link = add(q("version"), "a", "　返回当前工作台");
    link.href = "index.html";
  }
  q("locks").textContent = JSON.stringify(review.locks, null, 2);
  const film = track(q("film"), current, true);
  const jump = (t) => {
    film.pause();
    film.currentTime = Math.max(0, Math.min(t, current.seconds - 0.001));
  };
  q("play").onclick = () => toggle(film);
  if (!snapshot) {
    const feedback = add(q("count"), "small", "");
    feedback.textContent =
      "按播放器旁的批注按钮记录意见。需手调时，导出后导入为新版再批注。";
  }
  q("back").onclick = () => jump(film.currentTime - 1 / current.layout.fps);
  q("next").onclick = () => jump(film.currentTime + 1 / current.layout.fps);
  q("note").onclick = () =>
    q("frameflow-notes").shadowRoot.querySelector("#open").click();
  q("scrub").max = current.seconds;
  q("scrub").oninput = (e) => jump(+e.target.value);
  film.onpause = () => {
    q("play").textContent = "播放";
    film.repaint?.();
  };
  film.addEventListener("play", () => (q("play").textContent = "暂停"));
  const sync = () => {
    q("scrub").value = film.currentTime;
    document.querySelector("time").textContent =
      time(film.currentTime) + " / " + time(current.seconds);
  };
  film.ontimeupdate = sync;
  sync();
  q("effects").hidden = !current.actions.length;
  function change(field, value) {
    if (snapshot || !action) return;
    pendingEdits = true;
    window.frameflowUnbuilt = true;
    action[field] = value;
    (modified[action.id] ??= {})[field] = value;
    q("tuning").textContent =
      "手调未保存 · " + action.id + "　请导出后按本版编号导入";
    film.repaint();
  }
  function selectShot(s) {
    action = s;
    q("zoom").value = s.zoom;
    q("bend").value = s.bend;
    for (const item of q("keys").children)
      item.setAttribute("aria-pressed", item.dataset.id === s.id);
  }
  for (const s of current.actions) {
    const key = add(q("keys"), "button", time(s.hit) + " · " + s.id);
    key.dataset.id = s.id;
    key.onclick = () => {
      selectShot(s);
      jump(s.hit);
    };
  }
  if (current.actions.length) selectShot(current.actions[0]);
  for (const field of ["zoom", "bend"])
    q(field).oninput = (e) => {
      if (action) {
        jump(field === "bend" ? (action.start + action.hit) / 2 : action.hit);
        change(field, +e.target.value);
      }
    };
  q("patch").onclick = () => {
    if (!Object.keys(modified).length) {
      q("tuning").textContent = "请先点选动作并调整参数";
      return;
    }
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob(
        [JSON.stringify({ base: current.version, locks: modified }, null, 2)],
        { type: "application/json" },
      ),
    );
    a.download = "手调-" + current.version + ".json";
    a.click();
    pendingEdits = false;
    q("tuning").textContent =
      "已请求下载。请核对文件并导入为新版，再继续批注。";
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  };
  q("transcript").hidden = !current.cues.length;
  for (const c of current.cues)
    add(q("lines"), "button", time(c.at) + "　" + c.zh).onclick = () =>
      jump(c.at);
  q("count").textContent =
    review.notes.length +
    " 条意见 · " +
    review.notes.filter((n) => n.status !== "保留").length +
    " 处需要复核";
  for (const n of review.notes) {
    const r = add(q("notes"), "article");
    add(
      r,
      "small",
      n.origin +
        " · " +
        time(n.at) +
        (n.end != null ? " – " + time(n.end) : "") +
        " · " +
        n.kind,
    );
    add(r, "strong", n.status + "　" + n.text);
    if (n.quote) add(r, "p", n.quote);
    const d = [current, ...review.previous].find(
      (d) => parseInt(d.version.slice(1, 7), 10) === n.edition,
    );
    if (n.image && d) {
      const img = add(r, "img");
      img.loading = "lazy";
      img.alt = "原批注截图";
      img.src = d.version + "/" + n.id + (n.box ? ".marked" : "") + ".jpg";
    }
    for (const [a, b] of n.mapped)
      add(r, "button", time(a) + (b == null ? "" : " – " + time(b))).onclick =
        () => jump(a);
    if (d && d !== current) {
      const a = add(r, "a", " 查看原版");
      a.href = d.version + "/index.html#" + n.at;
    }
    add(r, "small", n.id);
  }
  q("past").hidden = !review.previous.length;
  for (const d of review.previous)
    q("old").add(new Option(d.version + "　" + d.message, d.version));
  q("old").onchange = () => {
    other = review.previous[q("old").selectedIndex];
    q("visit").href = other.version + "/index.html";
    q("compare").replaceChildren();
    q("ear").hidden = true;
    q("match").textContent = "";
  };
  if (review.previous.length) q("old").onchange();
  q("pair").onclick = () => {
    film.pause();
    const src = mapped(current, film.currentTime),
      at = src == null ? null : mapped(other, src, true);
    q("compare").replaceChildren();
    q("ear").hidden = true;
    if (at == null) {
      q("match").textContent = "此处在旧版没有保留";
      return;
    }
    const p = track(q("compare"), other);
    p.currentTime = at;
    q("ear").hidden = false;
    q("ear").onclick = () => toggle(p);
    q("match").textContent = "原片 " + time(src) + "　→　旧版 " + time(at);
  };
  q("restore").onclick = async () => {
    const flags = "--base " + current.version + " --restore " + other.version;
    try {
      await navigator.clipboard.writeText(flags);
      q("match").textContent = "已复制，作为工作台参数恢复为新版";
    } catch {
      q("match").textContent = flags;
    }
  };
  if (location.hash && Number.isFinite(+location.hash.slice(1)))
    jump(+location.hash.slice(1));
})();
