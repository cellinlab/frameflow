function attachNotes(config) {
  "use strict";
  if (document.querySelector('meta[name="frameflow-snapshot"]')) return;
  const host = document.createElement("div");
  host.id = "frameflow-notes";
  const launcher = document.getElementById("note");
  const slot = document.getElementById("note-slot");
  (slot || document.body).append(host);
  const ui = host.attachShadow({ mode: "open" });
  ui.innerHTML = `
  <style>
  :host{font:14px/1.6 system-ui;color:#182b29}
  *{box-sizing:border-box}
  button,select,input,textarea{font:inherit;color:inherit;border:1px solid #c9d6d0;border-radius:8px;background:white;padding:6px 10px;max-width:100%}
  button{cursor:pointer}button:disabled{opacity:.5;cursor:default}
  button:hover:not(:disabled){border-color:#18705a}
  #open,.solid{background:#125643;color:white;border-color:#125643}
  #open{position:static;white-space:nowrap;box-shadow:0 3px 10px #1234;padding:9px 16px;border-radius:22px}
  dialog{color:#182b29;border:0;border-radius:16px;background:#fafbf8;width:min(940px,96vw);padding:20px;max-height:94dvh}
  dialog::backdrop{background:#071d21ad}
  .row{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:8px 0}
  .grid{display:grid;gap:16px;grid-template-columns:minmax(0,2fr) minmax(210px,1fr)}
  .right{max-height:65vh;overflow:auto}
  canvas{display:block;touch-action:none;max-height:44vh;max-width:100%;margin:auto;cursor:crosshair;background:#152624}
  video{max-width:100%}
  #list button{width:100%;margin:4px 0;text-align:left;overflow-wrap:anywhere}
  .end{margin-left:auto} input{width:94px}textarea{width:100%;height:75px;resize:vertical}
  small{display:block;color:#4b6660}#info{color:#9e4319;min-height:22px}
  @media(max-width:700px){.grid{display:block}.right{max-height:none}dialog{padding:12px}#open{bottom:8px;right:8px}}
  </style>
  <button id="open">＋ 批注</button>
  <dialog aria-label="审片批注"><div class="row"><strong>审片批注</strong>
    <select aria-label="选择媒体" id="which"></select><button id="close" class="end">返回审片</button></div>
  <div class="grid"><section><canvas aria-label="拖动画框"></canvas>
    <small id="hint"></small>
    <div class="row">
      <label>起 <input type="number" id="start" min="0" step=".001"></label>
      <label>止 <input type="number" id="end" min="0" step=".001" placeholder="单点"></label>
      <button id="clear">清空框选</button>
    </div>
    <div class="row"><select id="kind" aria-label="批注类型">
      <option value="comment">修改建议</option><option value="keep">保护原段</option>
      <option value="pace">锁定节奏</option><option value="cut">剪口</option>
      <option value="caption">字幕</option><option value="layout">构图</option>
      <option value="sound">声音</option></select><small id="position"></small></div>
    <textarea placeholder="这里需要怎么改？保留哪句？" maxlength="1200"></textarea>
    <div class="row"><button class="solid" id="save">记下批注</button><button id="remove" hidden>移除所选</button>
    <button id="fresh">新建</button></div><small id="info" role="status"></small>
  </section><section class="right"><strong>本次修改单</strong><div id="list"></div>
    <div class="row"><button class="solid" id="export" disabled>导出批注 JSON</button><button id="copy">复制意见</button></div>
    <small>只在本页暂存。关闭前导出，存到本机保护目录。截图和意见不进发布包。</small>
  </section></div></dialog>`;
  const q = (s) => ui.querySelector(s),
    dialog = q("dialog"),
    canvas = q("canvas"),
    ctx = canvas.getContext("2d");
  const start = q("#start"),
    end = q("#end"),
    kind = q("#kind"),
    memo = q("textarea"),
    select = q("#which");
  const rows = [];
  let dirty = false,
    player,
    players,
    rect,
    anchor,
    editing = -1;
  const round = (x) => Math.round(x * 1000) / 1000;
  const info = (s) => (q("#info").textContent = s);
  const file = (p) =>
    decodeURIComponent(
      new URL(p.currentSrc || p.src, document.baseURI).pathname
        .split("/")
        .pop(),
    );
  const title = (p) => p.dataset.name || p.title || file(p);
  const binding = (p) =>
    p.dataset.sha ||
    config.files[p.getAttribute("src")] ||
    config.files[file(p)] ||
    null;
  function position() {
    const t = Number(start.value),
      a =
        player.tagName === "AUDIO" && config.timeline?.editedOnly
          ? null
          : config.timeline;
    const cue = a?.cues?.find((x) => x.at <= t && t < x.end);
    const part = a?.cuts?.find(
      (x) => !x.cut && x.at <= t && t < x.at + x.end - x.start,
    );
    return {
      cue: cue?.zh || "",
      ids: cue?.ids || [],
      camera: part ? round(part.start + t - part.at) : null,
    };
  }
  function paint(withBox = true) {
    const source = player._reviewSurface || player;
    const w = source.videoWidth || source.width,
      h = source.videoHeight || source.height;
    if (!w || !h || player.readyState < 2) {
      canvas.hidden = true;
      canvas.style.display = "none";
      return;
    }
    canvas.hidden = false;
    canvas.style.display = "block";
    canvas.width = Math.min(w, 960);
    canvas.height = Math.round((h * canvas.width) / w);
    ctx.drawImage(source, 0, 0, canvas.width, canvas.height);
    if (withBox && rect) {
      const [x, y, w, h] = rect.map(
        (a, i) => a * (i % 2 ? canvas.height : canvas.width),
      );
      ctx.strokeStyle = "#ffb240";
      ctx.lineWidth = 4;
      ctx.strokeRect(x, y, w, h);
    }
  }
  function loaded() {
    if (dialog.open) {
      paint();
      const { camera, cue } = position();
      q("#position").textContent =
        (camera == null ? "" : "原片 " + camera + "s  ") + cue;
    }
  }
  function focus(p, t) {
    if (player) {
      player.removeEventListener("seeked", loaded);
      player.removeEventListener("loadeddata", loaded);
    }
    player = p;
    player.addEventListener("seeked", loaded);
    player.addEventListener("loadeddata", loaded);
    if (player.readyState < 2) player.preload = "auto";
    start.value = round(t);
    q("#hint").textContent =
      (player.tagName === "VIDEO"
        ? "在画面上拖动框选。"
        : "独立音轨，按声音时间记录。") + "单位为秒，止点留空记单点。";
    if (Math.abs(player.currentTime - t) > 0.00051) player.currentTime = t;
    window.dispatchEvent(new CustomEvent("frameflow:seek", { detail: t }));
    loaded();
  }
  function fresh() {
    editing = -1;
    end.value = "";
    memo.value = "";
    kind.value = "comment";
    anchor = rect = null;
    q("#remove").hidden = true;
    info("");
    focus(
      players[select.selectedIndex],
      players[select.selectedIndex].currentTime,
    );
  }
  function open() {
    if (window.frameflowUnbuilt) {
      document.getElementById("warning").textContent =
        "手调后请先导出并导入工作台，再对新版批注";
      return;
    }
    players = [...document.querySelectorAll("video[src],audio[src]")].filter(
      (p) => p.getAttribute("src") && !p.hasAttribute("data-skip-notes"),
    );
    if (!players.length) return;
    const active =
      players.find((v) => !v.paused) ||
      players.find(
        (v) => v.getBoundingClientRect().width && v.tagName === "VIDEO",
      ) ||
      players[0];
    window.dispatchEvent(new Event("frameflow:pause"));
    players.forEach((p) => p.pause());
    select.replaceChildren(...players.map((p, i) => new Option(title(p), i)));
    select.selectedIndex = players.indexOf(active);
    dialog.showModal();
    fresh();
    list();
  }
  function point(e) {
    const b = canvas.getBoundingClientRect();
    return [(e.clientX - b.x) / b.width, (e.clientY - b.y) / b.height].map(
      (z) => Math.min(1, Math.max(z, 0)),
    );
  }
  canvas.onpointerdown = (e) => {
    canvas.setPointerCapture(e.pointerId);
    anchor = point(e);
  };
  canvas.onpointermove = (e) => {
    if (!anchor) return;
    const [x, y] = anchor,
      [a, b] = point(e);
    rect = [Math.min(x, a), Math.min(y, b), Math.abs(x - a), Math.abs(y - b)];
    paint();
  };
  canvas.onpointerup = canvas.onpointercancel = () => {
    anchor = null;
    if (rect && Math.min(...rect.slice(2)) < 0.005) rect = null;
    paint();
  };
  start.onchange = () => {
    if (start.value && +start.value >= 0 && +start.value < player.duration)
      focus(player, +start.value);
  };
  select.onchange = fresh;
  q("#fresh").onclick = fresh;
  q("#clear").onclick = () => {
    rect = null;
    paint();
  };
  q("#open").onclick = open;
  if (launcher) q("#open").hidden = true;
  q("#close").onclick = () => dialog.close();
  dialog.addEventListener("keydown", (e) => e.stopPropagation());
  function label(r) {
    return (
      r.name +
      " · " +
      r.at +
      (r.end == null ? "" : " – " + r.end) +
      "s · " +
      r.category +
      " · " +
      r.text
    );
  }
  function list() {
    const el = q("#list");
    el.replaceChildren();
    rows.forEach((r, i) => {
      const b = document.createElement("button");
      b.textContent = i + 1 + ". " + label(r);
      b.onclick = () => {
        const idx = players.findIndex(
          (p) =>
            binding(p) === r.sha && file(p) === r.file && title(p) === r.name,
        );
        if (idx < 0) {
          info("请先切回对应的播放组");
          return;
        }
        select.selectedIndex = idx;
        editing = i;
        rect = r.box;
        focus(players[idx], r.at);
        memo.value = r.text;
        kind.value = r.kind;
        end.value = r.end ?? "";
        q("#remove").hidden = false;
        info("正在修改第 " + (i + 1) + " 条");
      };
      el.append(b);
    });
    (launcher || q("#open")).textContent = rows.length
      ? "批注 · " + rows.length
      : "＋ 批注";
    q("#export").disabled = !rows.length;
  }
  q("#save").onclick = () => {
    const at = Number(start.value),
      stop = end.value ? Number(end.value) : null;
    if (!memo.value.trim()) return info("请填写意见");
    if (
      !start.value ||
      !Number.isFinite(player.duration) ||
      at < 0 ||
      at >= player.duration ||
      (stop !== null && !(stop > at && stop <= player.duration + 0.0005))
    )
      return info("检查时间范围或等媒体载入");
    if (["keep", "pace"].includes(kind.value) && stop === null)
      return info("保护或锁定需要填写止点");
    if (
      player.seeking ||
      Math.abs(player.currentTime - at) > 0.005 ||
      player.readyState < 2
    )
      return info("请等画面定位完成后再保存");
    let image = null;
    if (!canvas.hidden) {
      paint();
      try {
        image = canvas.toDataURL("image/jpeg", 0.8);
      } catch {
        /* file:// may forbid canvas readback. CLI takes the frame. */
      }
    }
    const row = {
      name: title(player),
      file: file(player),
      sha: binding(player),
      at,
      end: stop,
      box: rect,
      kind: kind.value,
      category: kind.selectedOptions[0].textContent,
      text: memo.value.trim(),
      ...position(),
      image,
    };
    if (editing < 0) rows.push(row);
    else rows[editing] = row;
    dirty = true;
    list();
    fresh();
    info(
      image || canvas.hidden
        ? "已记录，记得导出"
        : "已记下时间和选区，导入工作台时从本机视频补截图",
    );
  };
  q("#remove").onclick = () => {
    if (editing >= 0) {
      rows.splice(editing, 1);
      dirty = true;
      fresh();
      list();
    }
  };
  q("#copy").onclick = async () => {
    try {
      await navigator.clipboard.writeText(rows.map(label).join("\n"));
      info("已复制文字，完整信息请导出 JSON");
    } catch {
      info("当前浏览器禁止复制，请导出 JSON");
    }
  };
  q("#export").onclick = () => {
    const payload = {
      format: "frameflow.notes/v1",
      version: config.version,
      rows,
    };
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([JSON.stringify(payload, null, 2)], {
        type: "application/json",
      }),
    );
    a.download = "批注-" + (config.version || "review") + ".json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 12000);
    dirty = false;
  };
  addEventListener("beforeunload", (e) => {
    if (dirty && rows.length) {
      e.preventDefault();
      e.returnValue = true;
    }
  });
}
