// Art coordinates are low-resolution pixels. A fixed seed keeps foliage still on resize.
export function paintValley(canvas: HTMLCanvasElement, crossing: boolean) {
  const ctx = canvas.getContext("2d")!;
  const pixel = Math.max(2, Math.min(5, canvas.clientWidth / 430));
  const w = (canvas.width = Math.round(canvas.clientWidth / pixel));
  const h = (canvas.height = Math.round(canvas.clientHeight / pixel));
  const mobile = canvas.clientWidth < 700;
  const ground = Math.round(h * (mobile && !crossing ? 0.47 : 0.8));
  let seed = 371;
  function pick(n: number) {
    seed = (seed * 16807) % 2147483647;
    return Math.floor((seed / 2147483647) * n);
  }
  function rect(x: number, y: number, width: number, height: number, color: string) {
    ctx.fillStyle = color;
    ctx.fillRect(Math.round(x), Math.round(y), Math.round(width), Math.round(height));
  }
  function oval(x: number, y: number, rx: number, ry: number, color: string) {
    for (let row = -ry; row <= ry; row++) {
      const half = Math.round(rx * Math.sqrt(1 - (row / ry) ** 2));
      rect(x - half, y + row, 2 * half + 1, 1, color);
    }
  }
  const sky = ctx.createLinearGradient(0, 0, 0, ground * 0.76);
  sky.addColorStop(0, "#83d0fc");
  sky.addColorStop(0.58, "#baeaff");
  sky.addColorStop(1, "#fffbd2");
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, w, h);

  function cloud(x: number, y: number, s: number) {
    const pieces = [
      [0, 0, 50, 3],
      [5, -4, 41, 6],
      [9, -7, 13, 4],
      [17, -10, 19, 9],
      [20, -13, 11, 4],
      [24, -15, 5, 2],
      [34, -7, 6, 4],
      [45, -2, 9, 4],
      [54, 1, 4, 1],
    ];
    for (const [dx, dy, b, a] of pieces) rect(x + dx * s, y + dy * s, b * s, a * s, "#d8f6ff");
    for (const [dx, dy, b, a] of pieces) rect(x + dx * s, y + (dy - 2) * s, b * s, a * s, "#fffef3");
    rect(x + 12 * s, y + 5 * s, 24 * s, s, "#f6ffff");
    rect(x - 7 * s, y - s, 4 * s, s, "#fffef3");
  }
  cloud(-9, ground * 0.22, 1.25);
  cloud(w * 0.145, ground * 0.35, 0.63);
  cloud(w * 0.72, ground * 0.14, 0.62);
  cloud(w * 0.85, ground * 0.31, 1.32);
  cloud(w * 0.49, ground * 0.45, 0.66);
  cloud(w * 0.04, ground * 0.48, 0.46);
  for (const [x, y] of [
    [0.12, 0.14],
    [0.16, 0.18],
    [0.14, 0.2],
    [0.79, 0.32],
    [0.82, 0.29],
  ]) {
    rect(w * x, ground * y, 2, 1, "#487e9a");
    rect(w * x + 2, ground * y + 1, 2, 1, "#487e9a");
    rect(w * x + 4, ground * y, 2, 1, "#487e9a");
  }

  function mountain(center: number, top: number, radius: number) {
    for (let i = -radius; i <= radius; i++) {
      const rise = Math.abs(i) * 0.83 + Math.sin(i * 0.45) * 1.25 + pick(2);
      const y = top + rise;
      const lit = i + Math.sin(i * 0.23) * 6 < 1;
      if (y > ground) continue;
      rect(center + i, y, 1, ground - y, lit ? "#92c6de" : "#78abc9");
      const snow = radius * 0.28 - rise + Math.sin(i * 0.6) * 3;
      if (snow > 0) rect(center + i, y, 1, snow, lit ? "#fffee8" : "#d4eff4");
    }
  }
  mountain(w * 0.26, ground * 0.44, 78);
  mountain(w * 0.06, ground * 0.53, 58);
  mountain(w * 0.95, ground * 0.5, 74);
  mountain(w * 0.786, ground * 0.38, 84);
  mountain(w * 0.59, ground * 0.6, 50);

  function pine(x: number, y: number, size: number, shade: string, light: string) {
    rect(x, y - size, 1, size, shade);
    for (let row = 2; row < size - 1; row++) {
      const dx = Math.floor(row * 0.24 + (row % 4) * 0.45);
      rect(x - dx, y - size + row, dx * 2 + 1, 1, shade);
      rect(x - dx, y - size + row, dx, 1, light);
    }
  }
  const layers = [
    ["#7bc6bd", "#94d7c2"],
    ["#50a99b", "#62ba99"],
    ["#388779", "#419b77"],
  ];
  layers.forEach(([shade, light], level) => {
    for (let x = 0; x < w + 4; x++) {
      const y =
        ground * (0.72 + level * 0.103) +
        7 * Math.sin(x * 0.042 + level * 2) -
        Math.abs(x - w / 2) * 0.049 +
        Math.sin(x * 0.105) * 2;
      rect(x, y, 1, ground - y + 1, shade);
      if (pick(3) === 0) pine(x, y + 2, 4 + pick(6 + level * 5), shade, light);
    }
  });
  const water = Math.round(ground * 0.85);
  rect(0, water, w, ground - water + 2, "#65c7d6");
  rect(0, water, w, 2, "#bdece0");
  for (let i = 0; i < w * 0.5; i++) {
    rect(
      pick(w),
      water + pick(ground - water),
      2 + pick(11),
      1,
      ["#97e4e3", "#4db4ce", "#dcf9e5"][pick(3)],
    );
  }
  for (const side of [0, 1]) {
    for (let i = 0; i < w * 0.36; i++) {
      const x = side ? w - i : i;
      const y = ground - 8 - Math.cos(i * 0.026) * 9 - Math.sin(i * 0.08) * 2;
      rect(x, y, 1, ground - y + 3, "#548853");
      if (pick(6) === 0) pine(x, y + 1, 8 + pick(25), "#246356", "#388264");
      rect(x, y, 1, 3, "#88b83f");
    }
  }
  for (let x = 0; x < w; x += 16) {
    if (x > w * 0.32 && x < w * 0.79) continue;
    for (const y of [ground - 10, ground - 5]) {
      rect(x, y, 17, 4, "#6b4130");
      rect(x, y, 17, 2, "#ce8641");
      rect(x, y, 17, 1, "#ffc564");
    }
    rect(x, ground - 14, 5, 16, "#573e31");
    rect(x + 1, ground - 13, 3, 14, "#b7713c");
    rect(x + 1, ground - 13, 1, 13, "#efac51");
    rect(x + 1, ground - 14, 3, 1, "#f6c574");
    rect(x + 2, ground - 10, 1, 1, "#634339");
  }

  function leaves(x: number, y: number, r: number, dark: boolean) {
    const palette = dark
      ? ["#174f43", "#206248", "#308050", "#51a246", "#7abb46"]
      : ["#246345", "#378549", "#5bab40", "#8fcf3f", "#c0e852"];
    oval(x, y, r, Math.ceil(r * 0.81), palette[0]);
    oval(x, y - 2, r - 1, Math.floor(r * 0.72), palette[1]);
    oval(x - 1, y - r * 0.36, r - 2, Math.floor(r * 0.6), palette[2]);
    for (let i = 0; i < r * 2; i++) {
      const dx = pick(r * 2 - 4) - r + 2;
      const dy = Math.round(Math.sqrt(r * r - dx * dx) * (0.2 + pick(70) / 100));
      rect(
        x + dx,
        y - dy,
        2 + pick(4),
        1 + pick(3),
        palette[dy > r * 0.58 ? 3 + pick(2) : 1 + pick(3)],
      );
    }
  }
  function oak(x: number, y: number, scale: number) {
    const height = Math.round(72 * scale);
    for (let row = 0; row < height; row++) {
      const left = x - 7 * scale - Math.max(0, 7 - row) + Math.sin(row * 0.18) * 1.5;
      rect(left, y - row, 16 * scale + Math.max(0, 12 - 2 * row), 1, "#463835");
      rect(left + 2, y - row, 11 * scale, 1, "#825034");
      rect(left + 3, y - row, 4 * scale, 1, "#ae6e3e");
      if (pick(3) === 1) rect(left + 4 + pick(7), y - row, 2, 2, "#583b32");
      if (row > height * 0.38) {
        const branch = (row - height * 0.38) * 0.86;
        for (const sign of [-1, 1]) {
          rect(x + sign * branch - 4, y - row, 8, 2, "#543832");
          rect(x + sign * branch - 3, y - row, 4, 1, "#975631");
        }
      }
    }
    for (const [dx, dy, r] of [
      [-19, -51, 16],
      [15, -50, 20],
      [-7, -48, 20],
      [29, -60, 15],
      [-30, -66, 17],
      [10, -70, 25],
      [-14, -74, 22],
      [24, -73, 15],
      [0, -86, 20],
      [-20, -68, 15],
      [5, -65, 17],
    ]) {
      leaves(x + dx * scale, y + dy * scale, Math.round(r * scale), dy > -56);
    }
  }
  oak(w * 0.017, ground + 1, mobile ? 0.81 : 1.12);
  oak(w * 0.99, ground + 3, mobile ? 0.79 : 1.04);
  for (let i = 0; i < 32; i++) {
    const x = pick(Math.ceil(w * 0.22));
    leaves(i % 2 === 0 ? x : w - x, ground - 2 - pick(4), 5 + pick(7), pick(3) === 0);
  }
  rect(0, ground, w, h - ground, "#96cf4a");
  rect(0, ground + 3, w, h - ground - 3, "#afe05e");
  for (let i = 0; i < w * 1.25; i++) {
    const x = pick(w),
      y = ground + pick(h - ground);
    rect(x, y, 2 + pick(8), 1 + pick(2), ["#9bd34c", "#c7ea6b", "#89c449", "#bde75f"][pick(4)]);
  }
  for (let y = ground + 4; y < h; y++) {
    const t = (y - ground) / (h - ground);
    const mid = w * (0.665 - 0.11 * t * t) + Math.sin(5 * t) * 5;
    const half = w * (0.027 + 0.136 * t) + pick(5);
    rect(mid - half, y, half * 2, 1, "#d89c4d");
    rect(mid - half + 3, y, half * 2 - 6, 1, "#f4c978");
    for (let i = 0; i < 3; i++)
      rect(mid - half + pick(half * 2), y, 2 + pick(5), 1, ["#ffe19a", "#eeb163"][pick(2)]);
  }
  function flower(x: number, y: number, color: string) {
    rect(x, y - 4, 1, 5, "#418448");
    rect(x - 2, y - 2, 2, 1, "#509649");
    rect(x - 1, y - 6, 3, 3, color);
    rect(x - 2, y - 5, 5, 1, color);
    rect(x, y - 5, 1, 1, "#f99625");
  }
  for (let i = 0; i < w * 0.6; i++) {
    const x = pick(w),
      y = ground + pick(h - ground);
    if (x > w * 0.38 && x < w * 0.79) continue;
    rect(x, y - 2, 1, 3, "#579f40");
    rect(x + 1, y - 1, 1, 2, "#71b342");
    rect(x + 2, y - 3, 1, 3, "#72b13e");
    if (pick(5) === 0) flower(x, y, ["#fffceb", "#fff7f0", "#ff858a", "#ffe142"][pick(4)]);
  }
  function mushroom(x: number, y: number) {
    rect(x - 2, y - 5, 5, 6, "#824735");
    rect(x - 1, y - 4, 3, 4, "#ffecb4");
    rect(x - 5, y - 7, 11, 4, "#773139");
    rect(x - 4, y - 9, 9, 5, "#c23936");
    rect(x - 3, y - 10, 7, 4, "#ff5440");
    rect(x - 2, y - 9, 2, 2, "#fff4c4");
    rect(x + 2, y - 7, 2, 2, "#fff4c4");
    rect(x - 4, y - 6, 2, 1, "#fff4c4");
  }
  mushroom(w * 0.083, ground + 12);
  mushroom(w * 0.113, ground + 17);
  mushroom(w * 0.928, ground + 9);
  if (!mobile) {
    for (let i = 0; i < 12; i++)
      leaves(i % 2 ? pick(w * 0.15) : w - pick(w * 0.15), h + pick(8), 9 + pick(9), true);
  }
  if (crossing) {
    rect(w * 0.32, ground - 3, w * 0.36, h, "#485059");
    rect(w * 0.33, ground - 3, w * 0.34, h, "#737883");
    for (let x = w * 0.345; x < w * 0.67; x += w * 0.047) rect(x, ground + 2, w * 0.029, 14, "#fff9dc");
  }
}
