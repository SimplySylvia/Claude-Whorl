

export const GRID_W = 256;

export const GRID_H = 140;

export const BOX_W = 200;

export const BOX_H = 108;

export const TITLE_H = 28;

/* ================= LAYOUT AND ORTHOGONAL ROUTING =================
   Ideas taken from ELK Layered / Graphviz dot, simplified for small grid graphs:
   1. Reserve space before routing: a column gap grows to fit the widest label that must sit in it, and a row gap grows to fit
      the chips drawn under its boxes (the "label dummy node" idea: labels are part of layout, not pasted on afterwards).
   2. Route edges orthogonally through the gutters between rows and columns. Each candidate route is scored on length, bends,
      boxes it would cross (forbidden), segments it would share with an earlier edge (lanes are offset instead) and crossings.
   3. Place each label ON its edge with a solid backing (on-edge strategy), trying positions along every segment and keeping the
      first one that touches no box, chip or other label. Spacing values follow ELK's defaults scaled up for touch (see SPACE). */
export const SPACE = { col: 100, row: 84, pad: 14, lane: 16, label: 6, r: 10, ch: 28, cp: 18 };

export const labelWidth = t => Math.round(String(t).length * 6.9 + 22);

export const LABEL_H = 22;

export const chipWidth = t => Math.min(250, t.length * 6.9 + 22);
