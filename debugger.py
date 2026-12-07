#!/usr/bin/python
"""
    Author: Joell Preu
    Date:    2025-03-11

    GPIO debugger originally built for a Raspberry Pi and MCP23017 expanders.
    The simulation uses text allocation tables to build a button grid.
    Left- and right-clicks select the corresponding turnout direction.
"""

import os
import warnings
from pathlib import Path

import debugger_gui as dgui
import simulated_bus as i2c

DEMO_DIRECTORY = Path(__file__).resolve().parent / "examples"
TURNOUT_PULSE_MS = 500

bus = i2c.SimulatedBus()          # All register writes stay in memory
allocation_map = {}               # Allocated entries of textfiles
state_map = {}                    # State map of current saved states
initialized_set = set()           # Set of all found mux-reg combinations
current_port_values = {}          # Saved current GPIO bus values
pending_timers = {}               # Tk callback ID for each active turnout pulse


def read_and_allocate(directory=DEMO_DIRECTORY):
    """
    Load allocation*.txt tables in filename order, skipping invalid rows.

    Switches (W) and cross-switches (K) have two pin masks.
    Blocks (B) have one.

        W02 0x04 0x25 0x12 0x04 0x08  # Name Mux Address GPIO Left Right
        B04 0x04 0x23 0x12 0x01       # Name Mux Address GPIO Pin
    """
    used_pins = {}
    for existing_name, entry in allocation_map.items():
        for field in ('pin', 'left', 'right'):
            if field in entry:
                used_pins[entry['mux'], entry['reg'], entry['gpio'], entry[field]] = existing_name
    for file in sorted(os.listdir(directory)):
        if file.endswith(".txt") and file.startswith("allocation"):
            with open(Path(directory) / file, encoding="utf-8-sig") as table:
                for number, line in enumerate(table, 1):
                    fields = line.partition("#")[0].split()
                    if not fields:
                        continue

                    name = fields[0]

                    try:
                        if name.startswith(('W', 'K')):
                            pin_fields = ('left', 'right')
                        elif name.startswith('B'):
                            pin_fields = ('pin',)
                        else:
                            raise ValueError("name must start with B, W or K")
                        field_names = ('mux', 'reg', 'gpio', *pin_fields)
                        entry = {
                            key: int(fields[index], 16)
                            for index, key in enumerate(field_names, start=1)
                        }
                        if len(fields) != 1 + len(field_names):
                            raise ValueError("unexpected number of fields")
                        pins = [entry[key] for key in pin_fields]
                        for mask in [entry['mux'], *pins]:
                            if not (0 < mask < 256 and mask.bit_count() == 1):
                                raise ValueError("expected a single-bit channel or pin mask")
                        if not (
                            0x20 <= entry['reg'] <= 0x27
                            and entry['gpio'] in (i2c.GPIOA, i2c.GPIOB)
                        ):
                            raise ValueError("invalid expander or GPIO address")
                        if name in allocation_map or len(set(pins)) != len(pins):
                            raise ValueError("duplicate name or pin")
                        keys = [(entry['mux'], entry['reg'], entry['gpio'], pin) for pin in pins]
                        for key in keys:
                            if key in used_pins:
                                raise ValueError(f"pin already assigned to {used_pins[key]}")
                        used_pins.update(dict.fromkeys(keys, name))
                    except (ValueError, IndexError) as exc:
                        warnings.warn(f"{file}:{number}: skipping {name}: {exc}", stacklevel=2)
                        continue

                    allocation_map[name] = entry
                    state_map[name] = 'off'


def reset():
    """Cancel pulses, configure simulated ports as outputs and clear their states."""
    print("reset")
    for timer in pending_timers.values():
        dgui.root.after_cancel(timer)
    pending_timers.clear()
    for mux, reg in initialized_set:
        bus.write_byte(i2c.MUX, mux)
        bus.write_byte_data(reg, i2c.IODIRA, 0x00)
        bus.write_byte_data(reg, i2c.IODIRB, 0x00)
        # All fictional outputs are active-high. The real block polarity is unknown.
        for gpio in (i2c.GPIOA, i2c.GPIOB):
            bus.write_byte_data(reg, gpio, 0x00)
            current_port_values[(mux, reg, gpio)] = 0x00
    for name in state_map:
        state_map[name] = 'off'
        if name in dgui.buttons:
            dgui.update_button(name, 'off')


def initialize(directory=DEMO_DIRECTORY):
    """Reload allocations and initialize their simulated expanders."""
    if initialized_set:
        reset()
    allocation_map.clear()
    state_map.clear()
    current_port_values.clear()
    initialized_set.clear()
    read_and_allocate(directory)

    for entry in allocation_map.values():
        initialized_set.add((entry['mux'], entry['reg']))

    reset()


def set_bit(name, direction):
    """Toggle a block (direction=None) or pulse a turnout ('left' or 'right')."""
    entry = allocation_map[name]
    mux, reg, gpio = entry['mux'], entry['reg'], entry['gpio']
    current_state = state_map[name]

    if name.startswith("B"):
        new_state = 'on' if current_state == 'off' else 'off'
        pin = entry['pin']
    else:
        new_state = 'off' if current_state == direction else direction
        if current_state not in ('off', direction):
            # Release the previous direction before setting the new one.
            clear_bit(name, entry[current_state])
        pin = entry[direction]

    if new_state != 'off':
        current_gpio_values = current_port_values[(mux, reg, gpio)]
        current_gpio_values |= pin

        print("set_bit", name, current_gpio_values)
        bus.write_byte(i2c.MUX, mux)
        bus.write_byte_data(reg, gpio, current_gpio_values)
        current_port_values[(mux, reg, gpio)] = current_gpio_values
        state_map[name] = new_state

        if new_state != 'on':
            # Run bus writes and GUI updates on the same thread as button clicks.
            def end_pulse():
                if pending_timers.get(name) == timer:
                    del pending_timers[name]
                    clear_bit(name, pin)

            try:
                timer = dgui.root.after(TURNOUT_PULSE_MS, end_pulse)
            except Exception:
                clear_bit(name, pin)
                raise
            pending_timers[name] = timer

        dgui.update_button(name, new_state)
    else:
        clear_bit(name, pin)


def clear_bit(name, pin):
    """Clear the output bit, cancel any remaining pulse and mark the button off."""
    entry = allocation_map[name]
    mux, reg, gpio = entry['mux'], entry['reg'], entry['gpio']

    current_gpio_values = current_port_values[(mux, reg, gpio)]
    current_gpio_values &= ~pin

    print("clear_bit", name, current_gpio_values)
    bus.write_byte(i2c.MUX, mux)
    bus.write_byte_data(reg, gpio, current_gpio_values)
    current_port_values[(mux, reg, gpio)] = current_gpio_values
    state_map[name] = "off"
    if name in pending_timers:
        dgui.root.after_cancel(pending_timers.pop(name))

    dgui.update_button(name, "off")


def main():
    initialize()
    try:
        dgui.initialize(allocation_map, set_bit, reset)
        dgui.root.mainloop()
    finally:
        if dgui.root is not None:
            dgui.on_exit(reset)


if __name__ == "__main__":
    main()
