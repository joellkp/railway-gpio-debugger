# Railway GPIO Debugger

I built this Python tool to troubleshoot the rebuilt upper level of an H0 model railway. From a Raspberry Pi, we could select a track block, turnout or double-slip switch by name and test its wiring independently of the rest of the layout.

## Hardware interface

A wiring table maps each control in the Tkinter window to an I²C multiplexer channel, an MCP23017 GPIO expander and a pin on one of its ports. The debugger keeps track of the full port byte so switching one output preserves its neighbours. It keeps a block output set until the operator toggles it off. For turnouts and double-slip switches it sends a 500 ms pulse to the output for the selected direction.

## Try the simulation

The desktop demo uses a small fictional layout and stores register writes in memory. Left-click a block to toggle it, or use the left and right mouse buttons to switch a turnout.

On Windows, run from the project directory with Python 3.11 or later and Tk installed.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python debugger.py
```
