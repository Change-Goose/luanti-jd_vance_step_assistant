-- JD Vance as Step Assistant
-- Step backwards: play a sound, slowly turn the player by 180 degrees and
-- push them forward in three jerky steps. Movement is locked meanwhile.
-- Pressing forward + back together triggers the "bug": hops with damage.

local modname = core.get_current_modname()

-- Settings
local TRIGGER_DISTANCE = 1.0   -- nodes walked backwards to trigger
local STEP_LENGTH      = 2.0   -- nodes per forward step (3 x 2 = 6 nodes)
local SUB_MOVES        = 5     -- position updates that make up one step
local STEP_COUNT       = 3     -- number of forward steps
local TURN_DELAY       = 0.3   -- seconds to come to a stop before turning
local TURN_TIME        = 1.5   -- seconds for the 180 degree turn
local STEP_PAUSE       = 0.45  -- seconds of pause before each step
local END_PAUSE        = 0.3   -- seconds before controls are returned
local TAP_TIMEOUT      = 0.5   -- seconds before short back taps are forgotten
local BRAKE            = 8     -- stops leftover momentum on ground
local AIR_BRAKE        = 12    -- stops leftover momentum in the air
local BUG_HOP_HEIGHT   = 1.2   -- height of each bug hop in nodes
local BUG_DAMAGE       = 2     -- HP lost per bug hop (2 = one heart)
local BUG_PAUSE        = 0.7   -- pause between hops
local SOUND_NAME       = modname .. "_audio" -- sounds/<name>.ogg

local states = {} -- per player, indexed by name

local function new_state()
	return {back = 0, idle = 0, last_pos = nil,
		wait_release = false, seq = nil}
end

local function reset_detection(state)
	state.back, state.last_pos = 0, nil
end

-- Tell player_api (if present) not to override our animation
local function set_animation(player, anim, locked)
	if not core.global_exists("player_api") then
		return
	end
	player_api.player_attached[player:get_player_name()] = locked or nil
	player_api.set_animation(player, anim, 30)
end

local function is_blocked(pos)
	for _, height in ipairs({0.1, 0.9, 1.6}) do
		local node = core.get_node({x = pos.x, y = pos.y + height, z = pos.z})
		local def = core.registered_nodes[node.name]
		if not def or def.walkable then
			return true
		end
	end
	return false
end

-- Check the way in small parts so a step never goes through a wall.
-- Returns the free distance and the height at the end of it.
local function find_target(from, dir, length)
	local covered, y = 0, from.y
	local parts = math.ceil(length / 0.5)
	for i = 1, parts do
		local dist = length * i / parts
		local found
		-- Same height first, then slabs/stairs, then one node up
		for _, up in ipairs({0, 0.5, 1.0}) do
			local pos = {x = from.x + dir.x * dist, y = y + up, z = from.z + dir.z * dist}
			local front = {x = pos.x + dir.x * 0.3, y = pos.y, z = pos.z + dir.z * 0.3}
			if not is_blocked(pos) and not is_blocked(front) then
				found = pos.y
				break
			end
		end
		if not found then
			break
		end
		covered, y = dist, found
	end
	return covered, y
end

local function stop_sequence(player, state)
	local seq = state.seq
	if not seq then
		return
	end
	state.seq = nil
	-- The back key must be released once before the next trigger
	state.wait_release = true
	player:set_physics_override(seq.physics)
	set_animation(player, "stand", false)
end

local function start_sequence(player, state, bug)
	local physics = player:get_physics_override()
	local yaw = player:get_look_horizontal()

	state.seq = {
		phase = "turn",
		time = 0,
		start_yaw = yaw,
		dir = core.yaw_to_dir(yaw + math.pi),
		physics = {}, -- values to restore afterwards
		steps = 0,
		moved = 0,
		bug = bug,
	}
	reset_detection(state)

	-- Lock the movement keys but keep braking and collision working,
	-- so the steps are real movement without any teleporting
	local locked = {
		speed_walk = 0, speed_fast = 0, speed_crouch = 0, jump = 0,
		acceleration_default = BRAKE, acceleration_air = AIR_BRAKE,
	}
	for key in pairs(locked) do
		state.seq.physics[key] = physics[key] or 1
	end
	player:set_physics_override(locked)
	set_animation(player, "stand", true)
	core.sound_play(SOUND_NAME, {to_player = player:get_player_name(), gain = 1.0}, true)
end

-- Note: set_look_horizontal also re-sends the player position known to the
-- server. Only call it while the player stands still, never during a step.
local function update_turn(player, seq)
	if seq.time < TURN_DELAY then
		return
	end
	local progress = math.min((seq.time - TURN_DELAY) / TURN_TIME, 1)
	player:set_look_horizontal((seq.start_yaw + math.pi * progress) % (2 * math.pi))
	if progress < 1 then
		return
	end

	seq.base = player:get_pos()
	seq.phase = "walk"
	seq.time = 0
end

-- Prepare one step. The position is set directly, so the distance
-- does not depend on the client's movement physics.
local function start_step(player, seq)
	local from = {
		x = seq.base.x + seq.dir.x * seq.moved,
		y = player:get_pos().y,
		z = seq.base.z + seq.dir.z * seq.moved,
	}
	local covered, y = find_target(from, seq.dir, STEP_LENGTH)
	seq.step = {from = from, covered = covered, to_y = y, count = 0}
	seq.moved = seq.moved + covered
	seq.steps = seq.steps + 1

	if seq.bug and core.settings:get_bool("enable_damage") then
		player:set_hp(player:get_hp() - BUG_DAMAGE)
	end
	set_animation(player, "walk", true)
end

local function move_step(player, seq)
	local step = seq.step
	step.count = step.count + 1
	local f = step.count / SUB_MOVES
	local pos = {
		x = step.from.x + seq.dir.x * step.covered * f,
		y = f < 1 and math.max(step.from.y, step.to_y) or step.to_y,
		z = step.from.z + seq.dir.z * step.covered * f,
	}
	if seq.bug and f < 1 then
		local hop = {x = pos.x, y = pos.y + BUG_HOP_HEIGHT * math.sin(math.pi * f), z = pos.z}
		if not is_blocked(hop) then
			pos = hop
		end
	end
	player:set_pos(pos)

	if step.count >= SUB_MOVES then
		seq.step = nil
		seq.time = 0
		set_animation(player, "stand", true)
	end
end

local function update_walk(player, state, seq)
	if seq.step then
		move_step(player, seq)
		return
	end

	local pause = seq.bug and BUG_PAUSE or STEP_PAUSE

	if seq.steps >= STEP_COUNT then
		if seq.time >= END_PAUSE then
			stop_sequence(player, state)
		end
		return
	end

	if seq.time >= pause then
		start_step(player, seq)
	end
end

local function update_sequence(player, state, dtime)
	-- Abort if the player got into a boat, cart, etc.
	if player:get_attach() then
		stop_sequence(player, state)
		return
	end

	local seq = state.seq
	seq.time = seq.time + dtime
	if seq.phase == "turn" then
		update_turn(player, seq)
	else
		update_walk(player, state, seq)
	end
end

local function detect_step_back(player, state, dtime)
	if player:get_attach() or player:get_hp() <= 0 then
		reset_detection(state)
		return
	end

	local control = player:get_player_control()
	local pos = player:get_pos()

	-- Forward and back at the same time: trigger the bug on purpose
	if control.up and control.down then
		if not state.wait_release then
			start_sequence(player, state, true)
		end
		return
	end

	if not control.down then
		state.wait_release = false
		state.last_pos = nil
		state.idle = state.idle + dtime
		if state.idle > TAP_TIMEOUT or control.up then
			reset_detection(state)
		end
		return
	end

	state.idle = 0
	if state.wait_release then
		return
	end
	if state.last_pos then
		local dir = core.yaw_to_dir(player:get_look_horizontal())
		local dx, dz = pos.x - state.last_pos.x, pos.z - state.last_pos.z
		local backwards = -(dx * dir.x + dz * dir.z)
		-- Large jumps are teleports, not steps
		if backwards > 0 and backwards < 2 then
			state.back = state.back + backwards
		end
	end
	state.last_pos = pos

	if state.back >= TRIGGER_DISTANCE then
		start_sequence(player, state, false)
	end
end

core.register_globalstep(function(dtime)
	for _, player in ipairs(core.get_connected_players()) do
		local name = player:get_player_name()
		local state = states[name]
		if not state then
			state = new_state()
			states[name] = state
		end

		if state.seq then
			update_sequence(player, state, dtime)
		else
			detect_step_back(player, state, dtime)
		end
	end
end)

core.register_on_dieplayer(function(player)
	local state = states[player:get_player_name()]
	if state then
		stop_sequence(player, state)
	end
end)

core.register_on_leaveplayer(function(player)
	local name = player:get_player_name()
	if states[name] then
		stop_sequence(player, states[name])
		states[name] = nil
	end
end)
