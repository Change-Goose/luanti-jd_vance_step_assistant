(() => {
  const form = document.getElementById("userForm"), input = document.getElementById("username");
  const btn = form.querySelector("button"), hint = document.getElementById("nameHint");
  const foreign = new URLSearchParams(location.search).has("return");
  const S = {  // [Knopf, Hinweis] als Textnummern
    login: [810, 842], register: [840, 843], missing: [810, 844],
    locked: [841, 845], invalid: [5, 846], busy: [5, 847]
  };
  let state = "invalid", timer, seq = 0;
  const show = (s) => {
    state = s;
    const [label, note] = S[s] || S.busy;
    btn.textContent = t(label);
    hint.textContent = input.value ? t(note) : "";
    btn.disabled = !(s === "login" || s === "register");
  };
  const check = () => {
    clearTimeout(timer);
    show("invalid");
    const name = input.value.trim(), my = ++seq;
    if (!/^[A-Za-z0-9_.-]{3,32}$/.test(name)) return;
    hint.textContent = "…";
    timer = setTimeout(async () => {
      let s = "busy";
      try {
        const r = await fetch("/api/name", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({username: name})});
        s = (await r.json()).state;
      } catch (e) {}
      if (my !== seq) return;
      show(s === "register" && foreign ? "missing" : s);
    }, 400);
  };
  input.addEventListener("input", check);
  form.addEventListener("submit", (e) => {
    if (state !== "login" && state !== "register") {
      e.preventDefault();
      e.stopImmediatePropagation();
      check();
      return;
    }
    document.cookie = "wake_intent=" + state + "; Max-Age=60; Path=/; SameSite=Strict" + (location.protocol === "https:" ? "; Secure" : "");
  }, true);
  check();
})();
