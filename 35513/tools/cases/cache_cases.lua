local count = 0
local function hot(x)
  local t = {}
  for i = 1, 10 do t[i] = x * i end
  return t[10]
end
local function maybe_fail(n)
  if n % 25 == 0 then
    local bad = nil
    return bad.field
  end
  return n
end
local function update()
  count = count + 1
  local ok, err = pcall(maybe_fail, count)
  local v = hot(count)
  if not ok then print("run", count, err, v) end
  if count % 50 == 0 then print("run", count, "value", v, ("k"):rep(2)) end
  return update
end
return update
