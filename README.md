# Veil | A streaming privacy filter for screen capture

A lecturer wants to project lab assignments while keeping scores and roll numbers private. A capture device could put Veil between a trusted video source and an encoder. The source supplies rectangles for each frame. Veil replaces pixels inside them with black before forwarding the stream. A capture card with this block would need a video receiver, a trustworthy settings source and a downstream video interface. This project implements the digital filter and its verification environment.

## Start in two minutes

1. Open Veil.html offline. Drag the divider left to see the full filtered output. The original, normal and fault images are embedded. Never distribute such a comparison file containing real private data.
2. Click Early EOL. The source incorrectly says a row ends halfway through. The core blacks out the offending pixel and every subsequent pixel in the frame. Earlier pixels have already left the circuit. Returning to Normal shows a separate clean run.
3. Open reports/demo.vcd in GTKWave or follow the Vivado steps. Look at s_ready, m_ready, m_valid, m_rgb, m_hidden and m_fault. In the 4×2 test the two middle columns are masked. The output holds during three blocked cycles. On the second frame cfg_valid is low, so all eight outputs are black and flagged.
4. Find the logic responsible in rtl/veil.sv. Start with s_ready, then read the x/y counters, hit vector and fault logic.

## Vivado on Windows

Extract the whole folder, for example under C:/ece/Veil. In a fresh Vivado Tcl console run

    source {C:/ece/Veil/vivado/sim.tcl}

The script creates a disposable project under build/veil_sim and runs tests/tb.sv. Expect "PASS: mask, stall and missing policy". Zoom Fit in the waveform viewer. If signals are missing, add the tb scope to the wave window, restart and run all. For the manual route create an RTL project, add rtl/veil.sv as a design source and tests/tb.sv as a simulation source, set tb as simulation top and run behavioral simulation.

For synthesis use a separate Vivado command prompt in the extracted folder.

    vivado -mode batch -source vivado/map.tcl

The example part is an Artix-7 xc7a35tcpg236-1. Replace it in both scripts if needed. This is an internal IP block with a wide parallel configuration bus. Keep it out of context until a wrapper connects that bus to internal registers. The 10 ns clock and 1 ns I/O delays are example constraints. Inspect build/area.rpt and build/pre_route.rpt. Check worst slack, unconstrained paths and critical logic. Only claim hardware performance after implementation and measurement. No bitstream, pin assignments or HDMI support are included.

## Reproduce the checks

Linux or WSL with Bash, gzip, Make, a C++20 compiler, Python and Verilator 5. The tested Python packages were verilator 5.54.0 and yowasp-yosys 0.72.0.0.post1310.

    python3 -m pip install verilator==5.54.0 yowasp-yosys==0.72.0.0.post1310
    bash run.sh
    yowasp-yosys -s generic.ys

See reports/check.txt and reports/generic.log. The small test uses seed 1729 across 400 frames with randomly positioned regions, overlaps, one-pixel edges, gaps, downstream stalls, invalid geometry, missing policy, line faults and extra pixels. Its scoreboard checks the pending pixel and flags on every occupied cycle. Two separate 1920×1080 runs use a fictional RGB888 screen from tests/screen.rgb.gz. The C++ driver checks every transferred pixel and writes the DUT output. To view new frames with ImageMagick use

    magick -size 1920x1080 -depth 8 RGB:build/out.rgb normal.png
    magick -size 1920x1080 -depth 8 RGB:build/fault.rgb fault.png

The offline replay is a snapshot. Editing RTL does not update it automatically. Generic synthesis produced 2,501 generic cells including 250 enabled flip-flops. The optional native Yosys command yosys -s synth.ys targets Xilinx 7-series. The WebAssembly build stopped during ABC mapping here. Vivado scripts have not been run. Generic cells are not FPGA LUTs or physical area.

## Hardware contract

- One rising-edge clock, active-high synchronous reset. A transfer happens when valid and ready are both high. Hold payload and sidebands steady while stalled. Reset discards pending data.
- Each pixel is 24-bit RGB, no blanking. s_sof marks the first pixel, s_eol the last in each row. A SOF always starts a new frame, even after an interrupted frame. Output markers mirror accepted inputs, including malformed markers. A receiver should discard faulted frames if it requires valid geometry.
- WIDTH and HEIGHT are 1 to 4095. REGIONS is positive. Each 48-bit slot, starting at bit 48*i, contains x0, y0, x1, y1 in ascending 12-bit fields. Bounds are inclusive at the start and exclusive at the end. Overlaps use the union. For x=1,2 and y=0,1 pack {12'd2,12'd3,12'd0,12'd1}.
- Present cfg_valid, cfg_enable and cfg_rect with the first pixel and hold through acceptance. Frame settings bypass the registers for that first pixel, then remain frozen. No enabled region, invalid enabled rectangle or missing settings forces black. An unexpected line ending or missing expected line ending forces black from detection until a valid new frame. m_hidden marks every blacked-out pixel. m_fault distinguishes a fault from ordinary masking.
- One registered output, one pixel per clock under continuous ready and valid. No frame buffer. A 1080p60 active-only stream needs 124.416 million pixels/s before overhead. This is a requirement, not a measured clock rate. A non-stallable input needs additional buffering and an overflow policy.
- The source must know where the content is. Scrolling, a stale rectangle marked valid, incorrect SOF or lost pixels before detection can expose content. The block has no OCR, identity recognition, freshness check or rollback. Use synthetic data for demos.

## Make the design your own

Before adding this to a résumé, change the first test mask to cover only (0,0), update the expected expression and demonstrate why the first-pixel bypass matters. Then compare one and four regions in synthesis by changing REGIONS and recording flip-flops, LUTs and timing under identical constraints. A useful extension is a frame ID supplied independently by the stream and policy source. Test mismatches, wraparound, stalls and recovery.

Interview question: Why use hardware? In a capture device the filter can run directly in the existing pixel stream with fixed work per pixel and no copy of the full frame. A software mask is simpler for a desktop-only application. The hardware tradeoff is extra parallel comparison logic and the need to supply correct coordinates on time.
