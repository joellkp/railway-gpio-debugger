"""In-memory implementation of the SMBus writes used by the GPIO debugger."""

# MCP23017, BANK=0 (Microchip DS20001952D, Table 3-1).
IODIRA, IODIRB = 0x00, 0x01
GPIOA, GPIOB = 0x12, 0x13
# TCA9548A with address pins low (TI TCA9548A data sheet, Device Address).
MUX = 0x70


class SimulatedBus:
    def __init__(self) -> None:
        self.channel = None
        self.registers: dict[tuple[int, int, int], int] = {}

    def write_byte(self, address: int, channel: int) -> None:
        """Select one mux channel for the following expander write."""
        if address != MUX or not (0 < channel < 256 and channel.bit_count() == 1):
            raise ValueError("Expected the mux address and one channel bit")
        self.channel = channel

    def write_byte_data(self, address: int, register: int, value: int) -> None:
        if self.channel is None:
            raise ValueError("Select a mux channel before writing")
        self.registers[self.channel, address, register] = value
