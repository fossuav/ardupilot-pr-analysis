-- cases an image could get wrong: string identity, metamethods, reserved
-- words as keys, long strings, closures, line numbers in errors
local out = {}
local function p(...)
    local args = table.pack(...)
    local t = {}
    for i = 1, args.n do t[#t + 1] = tostring(args[i]) end
    out[#out + 1] = table.concat(t, ' ')
end

-- constant key looked up with a string made at run time
local t = { alpha = 1, ['end'] = 2, ['and'] = 3, _ENV_like = 4 }
p('runtime key', t[('al' .. 'pha')], t[string.lower('END')], t[string.format('%s', 'and')])

-- string made at run time used as a key, then looked up with a constant
local u = {}
u[string.rep('b', 3)] = 'bbb'
u[table.concat({'ga', 'mma'})] = 'g'
p('constant lookup', u.bbb, u.gamma)

-- metamethods, which the VM finds through its own copies of their names
local mt = { __index = function(_, k) return 'idx:' .. k end,
             __add = function(a, b) return a.v + b.v end,
             __tostring = function(s) return 'obj' .. s.v end,
             __eq = function(a, b) return a.v == b.v end,
             __len = function() return 42 end,
             __call = function(self, x) return x * 2 end }
local a = setmetatable({ v = 1 }, mt)
local b = setmetatable({ v = 1 }, mt)
p('metamethods', a.missing, a + b, tostring(a), a == b, #a, a(21))
p('string methods', ('xyz'):upper(), ('a,b,c'):gsub(',', ';'))

-- long strings, as constants and keys
local long1 = 'this constant is longer than forty characters so it is a long string'
local long2 = 'this constant is longer than forty ' .. 'characters so it is a long string'
local lt = { [long1] = 'found' }
p('long strings', long1 == long2, lt[long2], #long1)

-- closures and upvalues shared between functions
local function counter()
    local n = 0
    return function() n = n + 1; return n end, function() return n end
end
local inc, get = counter()
inc(); inc()
p('closures', get(), table.pack(counter()).n)

-- varargs and integer/float constants
local function va(...) return table.pack(...).n, ... end
p('varargs', va(1, 2.5, nil, 'x'))
p('numbers', 7 // 2, 7 / 2, 2^10, math.maxinteger, -0.0 == 0.0, 1e300 * 10)

-- error positions come from the line table
local ok, err = pcall(function() local x = nil; return x.field end)
p('error line', ok, err)
ok, err = pcall(error, 'raised')
p('error value', ok, err)

-- many collections while closures over image functions come and go
for _ = 1, 200 do
    local f = counter()
    f()
    local s = {}
    for i = 1, 50 do s[i] = tostring(i) .. 'x' end
end
gc_collect()
p('after gc', t.alpha, u.gamma, a.missing, get())

-- load() compiles in RAM and must still see image strings as the same strings
local f = load("return ({alpha = 'from load'}).alpha, ...")
p('load', f('extra'))

for _, line in ipairs(out) do print(line) end
return function() return #out end
