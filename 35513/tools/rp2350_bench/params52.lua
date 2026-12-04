-- bench only: a script that adds a table of 52 parameters as it loads,
-- as a large applet does, and reports how long that took
local t0 = micros()
local KEY = 107
assert(param:add_table(KEY, "PRM_", 52), "could not add param table")
for i = 1, 52 do
    assert(param:add_param(KEY, i, "P" .. i, i), "could not add param")
end
local dt = (micros() - t0):toint()
local function update()
    gcs:send_text(6, string.format("PRM 52 params added in %d us", dt))
    return update, 3000
end
return update, 100
