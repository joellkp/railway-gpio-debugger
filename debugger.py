#!/usr/bin/python
"""
    Author: Joell Preu
    Date:    2025-03-11

    Debugging Software for MCP23017 running via a Raspberry Pi and using
    the I2C Bus to manage the registers. It uses a clear visibility user
    interface to make the debugging as simple as possible. Allocation
    tables in textfiles made by the user of this software are required
    in order to use this software.
    The User Interface contains a simple buttongrid and visual feedback.
    Switch-buttons have the additional rightclick functionality to
    switch between a left and right state.
"""

import os
import warnings
from pathlib import Path

import debugger_gui as dgui
import simulated_bus as i2c

DEMO_DIRECTORY = Path(__file__).resolve().parent / "examples"
bus = i2c.SimulatedBus()          # All register writes stay in memory
allocation_map = {}               # Allocated entries of textfiles
state_map = {}                    # State map of current saved states
initialized_set = set()           # Set of all found mux-reg combinations
current_port_values = {}          # Saved current GPIO bus values
pending_timers = {}               # Tk callback ID for each active turnout pulse


def read_and_allocate(directory=DEMO_DIRECTORY):
    """
    Reads and allocates all found textfiles starting with the name
    "allocation" and puts them into variables. Allocation maps require
    a strict order of arguments to have the entry register.
    Corrupted lines will be skipped.
    Examples:
          Switches and cross-switches require 6 arguments.
          One additional over blocks for left and right pins.
        Each type requires a different starting letter for the name.
        W - Switches, K - Cross-Switches, B - Blocks.

        Name Mux Bus GPIO Left Right
        W02 0x04 0x25 0x12 0x04 0x08

        Similarly, for blocks:

        Name Mux Bus GPIO Pin
        B04 0x04 0x23 0x12 0x01
    """
    used_pins = {}
    for existing_name, entry in allocation_map.items():
        for field in ('pin', 'left', 'right'):
            if field in entry:
                used_pins[entry['mux'], entry['reg'], entry['gpio'], entry[field]] = existing_name
    for file in sorted(os.listdir(directory)):
        if file.endswith(".txt") and file.startswith("allocation"):
            with open(Path(directory) / file, encoding="utf-8-sig") as f:
                for number, line in enumerate(f, 1):

                    # Skipping empty and comment lines
                    value = line.partition("#")[0].split()
                    if not value:
                        continue

                    name = value[0]

                    try:
                        # Creates the entry with split arguments
                        if name.startswith(('W', 'K')):
                            entry = {'mux': int(value[1], 16),
                                      'reg': int(value[2], 16),
                                      'gpio': int(value[3], 16),
                                      'left': int(value[4], 16),
                                      'right': int(value[5], 16)}
                        elif name.startswith('B'):
                            entry = {'mux': int(value[1], 16),
                                      'reg': int(value[2], 16),
                                      'gpio': int(value[3], 16),
                                      'pin': int(value[4], 16)}
                        else:
                            raise ValueError("name must start with B, W or K")
                        pins = [entry['pin']] if name.startswith('B') else [
                            entry['left'], entry['right']]
                        if len(value) != 4 + len(pins):
                            raise ValueError("unexpected number of fields")
                        for mask in [entry['mux'], *pins]:
                            if not (0 < mask < 256 and mask.bit_count() == 1):
                                raise ValueError("expected a single-bit channel or pin mask")
                        if not (0x20 <= entry['reg'] <= 0x27 and
                                entry['gpio'] in (i2c.GPIOA, i2c.GPIOB)):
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

                    # Saves the entry with default state off
                    allocation_map[name] = entry
                    state_map[name] = 'off'


def reset():
    """
    Resets all mux and bus register combinations and sets each IODIR to
    "output" as well as resets each GPIO register.
    """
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
    """
    Initializes the debugger and prepares everything for the GUI.
    """
    if initialized_set:
        reset()
    allocation_map.clear()
    state_map.clear()
    current_port_values.clear()
    initialized_set.clear()
    read_and_allocate(directory)

    # Finds all possible mux and bus register combinations and puts them
    # into the initialized set
    for name, entry in allocation_map.items():
        combo = (entry['mux'], entry['reg'])
        if combo not in initialized_set:
            initialized_set.add(combo)

    reset()


def set_bit(name, arg):
    """
    Sets the specified bit upon button press.
    Args:
        name: Name of the button and entry.
        arg: (optional) For left and right distinction in Switches
    Examples:
        set_bit('W05', 'left') would set the left pin of Switch W05 and
        optionally clear the right pin if already set to right.
    """
    entry = allocation_map[name]
    mux, reg, gpio = entry['mux'], entry['reg'], entry['gpio']
    # Get current saved values
    current_state = state_map[name]

    # Case distinction for new state for button category since
    # switch-buttons allow a left and right-click
    if name.startswith("B"):
        new_state = 'on' if current_state == 'off' else 'off'
        pin = entry['pin']
    else:
        new_state = 'off' if current_state == arg else arg
        if current_state != 'off' and current_state != arg:
            # If switch state is already set to left or right,
            # turns previous off
            clear_bit(name, entry[current_state])
        pin = entry[arg]

    if new_state != 'off':
        current_gpio_values = current_port_values[(mux, reg, gpio)]
        current_gpio_values |= pin

        # Set new values per I2C Bus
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
                timer = dgui.root.after(500, end_pulse)
            except Exception:
                clear_bit(name, pin)
                raise
            pending_timers[name] = timer

        # Update GUI button to new state
        dgui.update_button(name, new_state)
    else:
        clear_bit(name, pin)


def clear_bit(name, pin):
    """
    Clears the specified GPIO register bit.
    Args:
        name: Name of the entry.
        pin: Pin of the entry's GPIO register which needs to be cleared.
    """
    # Get current saved values
    entry = allocation_map[name]
    mux, reg, gpio = entry['mux'], entry['reg'], entry['gpio']

    # Clear bit and save new values
    current_gpio_values = current_port_values[(mux, reg, gpio)]
    current_gpio_values &= ~pin

    # Set new values per I2C Bus
    print("clear_bit", name, current_gpio_values)
    bus.write_byte(i2c.MUX, mux)
    bus.write_byte_data(reg, gpio, current_gpio_values)
    current_port_values[(mux, reg, gpio)] = current_gpio_values
    state_map[name] = "off"
    if name in pending_timers:
        dgui.root.after_cancel(pending_timers.pop(name))

    # Update GUI button to new state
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
