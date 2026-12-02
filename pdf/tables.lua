-- Pandoc Lua filter used by build_pdf.py (LaTeX engines only).
-- Gives every table a shaded, bold header row and a little breathing room on the left and
-- right edge of the first and last column (LaTeX tables otherwise start flush with the text,
-- which looks cramped once the header is shaded).
-- Works with pandoc 2.9 (old table model) and with pandoc 2.10 and later (new table model).

local PAD = '\\hspace*{5pt}'

local function raw(s) return pandoc.RawInline('latex', s) end

-- Surround the content of one cell (a list of blocks) with extra inline items.
local function decorate(blocks, before, after, bold)
  if #blocks == 0 then
    blocks = pandoc.List({ pandoc.Plain({}) })
  end
  local first, last = blocks[1], blocks[#blocks]
  if first.t ~= 'Plain' and first.t ~= 'Para' then
    blocks:insert(1, pandoc.Plain({}))
    first = blocks[1]
  end
  if last.t ~= 'Plain' and last.t ~= 'Para' then
    blocks:insert(pandoc.Plain({}))
    last = blocks[#blocks]
  end
  if bold then
    for _, b in ipairs(blocks) do
      if b.t == 'Plain' or b.t == 'Para' then
        b.content = pandoc.List({ pandoc.Strong(b.content) })
      end
    end
  end
  local head = pandoc.List(before)
  head:extend(first.content)
  first.content = head
  if last == first then
    last = first
  end
  for _, item in ipairs(after) do last.content:insert(item) end
  return blocks
end

local function cell_edges(index, count, header)
  local before, after = {}, {}
  if header then table.insert(before, raw('\\cellcolor{hbhead}')) end
  if index == 1 or index == count then
    table.insert(before, raw(PAD))
    table.insert(after, raw(PAD))
  end
  return before, after
end

-- New table model (pandoc >= 2.10)
local function fix_rows(rows, header)
  for _, row in ipairs(rows) do
    local n = #row.cells
    for i, cell in ipairs(row.cells) do
      local before, after = cell_edges(i, n, header)
      cell.contents = decorate(cell.contents, before, after, header)
    end
  end
end

-- Old table model (pandoc 2.9): a header is a list of cells, every cell is a list of blocks
local function fix_old_row(cells, header)
  local n = #cells
  for i, cell in ipairs(cells) do
    local before, after = cell_edges(i, n, header)
    cells[i] = decorate(cell, before, after, header)
  end
end

-- Relative column widths. When a table has a long text cell, pandoc divides the width using
-- the length of the |---| lines, which usually gives equal columns. Use the text length instead,
-- so short columns stay narrow and the long text column gets the room.
local MIN_CHARS = 12

local function weights(cell_texts)
  local total, w = 0, {}
  for i, longest in ipairs(cell_texts) do
    w[i] = math.max(longest, MIN_CHARS)
    total = total + w[i]
  end
  for i = 1, #w do w[i] = w[i] / total end
  return w
end

local function longest_texts(rows, count, texts)
  for _, cells in ipairs(rows) do
    for i = 1, count do
      local cell = cells[i]
      if cell then
        local len = utf8.len(pandoc.utils.stringify(cell)) or 0
        if len > (texts[i] or 0) then texts[i] = len end
      end
    end
  end
end

function Table(tbl)
  if tbl.head ~= nil then
    -- new table model (pandoc >= 2.10)
    local explicit = false
    for _, spec in ipairs(tbl.colspecs) do
      if type(spec[2]) == 'number' and spec[2] > 0 then explicit = true end
    end
    if explicit then
      local texts, n = {}, #tbl.colspecs
      local function collect(rows)
        local list = {}
        for _, row in ipairs(rows) do
          local cells = {}
          for i, cell in ipairs(row.cells) do cells[i] = cell.contents end
          table.insert(list, cells)
        end
        longest_texts(list, n, texts)
      end
      collect(tbl.head.rows)
      for _, body in ipairs(tbl.bodies) do collect(body.body) end
      local w = weights(texts)
      for i, spec in ipairs(tbl.colspecs) do tbl.colspecs[i] = { spec[1], w[i] } end
    end
    fix_rows(tbl.head.rows, true)
    for _, body in ipairs(tbl.bodies) do
      fix_rows(body.body, false)
    end
    fix_rows(tbl.foot.rows, false)
    return tbl
  end
  -- pandoc 2.9: the element has .headers (a list of cells) and .rows (lists of cells)
  local headers, rows = tbl.headers, tbl.rows
  local explicit = false
  for _, w in ipairs(tbl.widths) do if w > 0 then explicit = true end end
  if explicit then
    local texts, n = {}, #tbl.widths
    longest_texts({ headers }, n, texts)
    longest_texts(rows, n, texts)
    tbl.widths = weights(texts)
  end
  if headers and #headers > 0 then fix_old_row(headers, true) end
  for _, row in ipairs(rows or {}) do fix_old_row(row, false) end
  tbl.headers = headers
  tbl.rows = rows
  return tbl
end
