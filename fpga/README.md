# Veil DMA bridge

The desktop path uses a browser for live masking. The AXI4-Stream design is a separate hardware implementation of the same 1280 × 720 policy. The Check RTL button exercises the synthesizable wrapper through a compiled Verilator executable. It does not require board access.

## Reproduce in Linux or WSL

From the repository root install a C++20 compiler, Make, Python, NumPy and Verilator 5. Then run

    bash fpga/build.sh
    python3 tests/test_v2.py
    python3 studio/server.py --headless

Use the printed loopback URL in a desktop browser on the same computer. The helper and simulator must run in the same environment. If the simulator is built after startup, restart the helper and reload. The browser compares the filtered preview's RGB channels with the simulation. Python also compares all four output bytes, including flags, against a NumPy reference. A same-frame comparison works even if another OCR request is in flight.

## Stream format

One 32-bit little-endian transfer per word. TKEEP must be 0xF. Assert TLAST only on the last pixel. Assert aresetn low across a rising clock edge to reset both endpoints. The source must hold valid words stable until ready.

| Offset in words | Input |
| --- | --- |
| 0 | 0x56454900 OR the 4-bit region enable mask |
| 1 to 6 | Four packed 48-bit rectangles, least significant first |
| 7 to 921606 | 921600 raster pixels, bytes R G B ignored |

Each rectangle holds x0, y0, x1 and y1, 12 bits each from least significant to most significant. End coordinates are exclusive. The output contains 921600 words with R, G, B and a flag byte. Flag bits 0 to 3 are hidden, fault, end of line and start of frame. The top four flag bits are zero. The pixel bytes pass through unchanged outside a mask.

An invalid marker, disabled policy or invalid enabled rectangle blacks the frame. A partial word or unexpected TLAST blacks output from detection through the expected end. This is a fixed-length interface. If a sender truncates a packet or loses alignment, reset both sides before resuming. A missing transfer can otherwise leave DMA waiting. A downstream consumer should discard faulted frames.

## Physical experiment on a Zynq board with PYNQ

No overlay is bundled. Choose a supported board and its matching Vivado preset. The example out-of-context script targets xc7z020clg400-1. It estimates the core separately and cannot generate a board bitstream by itself.

1. In Vivado, add rtl/veil.sv and rtl/veil_axis.sv. Package veil_axis as an IP with 32-bit S_AXIS and M_AXIS interfaces. Associate both with aclk and active-low aresetn. Alternatively use an RTL module reference if supported by your installation.
2. Create a block design with the Zynq processing system and AXI DMA named axi_dma_0. Use simple mode, both channels, 32-bit streams, and a buffer length register of at least 23 bits. Set both streaming paths to carry TKEEP and TLAST.
3. Connect DMA MM2S to Veil S_AXIS and Veil M_AXIS to DMA S2MM. Connect the AXI-Lite control port to the processor and DMA memory ports to DDR via the high-performance ports. Use one clock domain with synchronized reset. Assign addresses and validate.
4. Check timing after implementation. Export matching veil.bit and veil.hwh to the board. Copy the repository and a JSON file from Save policy to the board.
5. Run the following on the board from the repository root, with PYNQ available.

       python3 fpga/pynq_demo.py veil.bit veil-policy.json

The runner loads the overlay and checks five synthetic frames against a reference. It reports end-to-end DMA transaction time including software overhead. It does not send your real desktop to the board. If a DMA transfer hangs, check clock, reset, length, status and TLAST with an ILA before restarting.

[DMA reference](https://pynq.readthedocs.io/en/latest/pynq_libraries/dma.html)
