# Veil Studio 2.0

Choose a window, cover private content, then share a separate filtered window. The same rectangle coordinates drive a synthesizable SystemVerilog video filter. You can compare a captured frame with the RTL pixel by pixel.

## Start on Windows

Download the repository ZIP and **extract it**. Choose either path.

| Goal | Open |
| --- | --- |
| Try the editor and manual masking without installing dependencies | Open **studio/index.html** in Chrome or Edge |
| Use local OCR and virtual camera support | Install 64-bit Python 3.12, then double-click **Start-Veil.bat** |
| See the original full-HD fault replay | Open **Veil.html** |
| Simulate the AXI hardware or plan a board experiment | Read the [FPGA guide](fpga/README.md) |

The launcher creates a private Python environment on the first run and downloads the packages listed in studio/requirements.txt. Keep its terminal open. If the browser does not open, use the printed loopback URL. If capture is unavailable from a local file, use the launcher. Close the output and stop capture before closing the helper with Ctrl+C.

## First demonstration

1. Start with the fictional lab sheet. Select **Open output window**. Put it beside the control desk.
2. Choose **Edit zones**. Observe the output go black. The editor alone shows the original. Use the × button to remove a mask, then drag a rectangle over a different field. Choose **Apply masks**.
3. For an OCR-only demonstration, choose **Clear all** inside the editor and apply. Turn on **Automatic masking** with the helper running. Look for the email and roll-number column. Add a manual mask for marks. OCR does not automatically know which marks are private.
4. Select **Capture window** and choose a separate application containing fictional data. Draw up to four rectangles and apply. Inspect the output before sharing. If the source is resized the desk may require a new capture.
5. In a meeting, share **only the Veil — Output window**. Do not share the original, the control desk, or your entire screen. Avoid capturing Veil itself. Keep the desk visible to reduce browser throttling.
6. For a camera feed on Windows, install the [OBS virtual camera driver](https://github.com/letmaik/pyvirtualcam#installation) with OBS Studio. Leave OBS's own sender stopped, click **Start virtual camera**, then select the virtual device in the meeting. Check the meeting preview. The window path works independently of the camera. No audio is captured.
7. **Stop & blank output** ends capture and stops the camera sender. Also end sharing in the meeting. A meeting client may retain a previous frame.

## How privacy works

- Studio fits the captured image inside 1280 × 720. Manual masks stay at fixed coordinates. If you scroll or move a field, review the masks again.
- Optional RapidOCR runs locally on each selected frame. Rules match likely emails, lab identifiers, long digit sequences and labels including OTP, PIN and password. The app expands some detections to full rows, groups aligned cells and combines overlapping boxes. It applies results to the scanned frame. While OCR runs you may see the last filtered frame. Expect lower frame rates with OCR enabled.
- With no masks or more than four separate zones, output is black. A failed OCR request blanks output. An undetected field can still be visible when other masks exist. This is a prototype. Use synthetic data for evaluation.
- The helper binds to loopback. OCR and Check RTL receive original frame data in local memory. The camera receives processed pixels. There is no remote inference service or automatic frame recording. **Save policy** downloads coordinates only.
- Frame rate measures processed previews per second. Processing time includes local OCR when enabled and excludes downstream meeting latency. Masked area counts overlaps once. These figures are software measurements.
- Browser masking is the default path. Check RTL invokes a simulated chip for one frame at a time. The [board runner](fpga/pynq_demo.py) is a separate experiment for a custom PYNQ overlay. No physical acceleration or timing closure is claimed.

## Development and verification

    python -m pip install -r studio/requirements.txt
    python studio/server.py

To test the new hardware and browser on Linux or WSL with the desktop dependencies installed, run the following from the repository root. A C++ compiler, Make and Verilator 5 are required.

    bash fpga/build.sh
    python tests/test_v2.py
    python -m pip install playwright
    python -m playwright install chromium
    python tests/browser.py

Set CHROME_BIN to an existing Chromium executable if needed. The browser test substitutes a generated video stream for a physical screen-selection prompt and runs real OCR and RTL. It does not start a camera unless VEIL_TEST_NO_CAMERA is explicitly set for a driverless test machine. See [verification notes](reports/v2.md).

## Original 1080p RTL replay and core tests

1. Open Veil.html offline. Drag the divider left to see the full filtered output. The original, normal and fault images are embedded. Never distribute such a comparison file containing real private data.
2. Click Early EOL. The source incorrectly says a row ends halfway through. The core blacks out the offending pixel and every subsequent pixel in the frame. Earlier pixels have already left the circuit. Returning to Normal shows a separate clean run.
3. Open reports/demo.vcd in GTKWave or follow the Vivado steps. Look at s_ready, m_ready, m_valid, m_rgb, m_hidden and m_fault. In the 4×2 test the two middle columns are masked. The output holds during three blocked cycles. On the second frame cfg_valid is low, so all eight outputs are black and flagged.
4. Find the logic responsible in rtl/veil.sv. Start with s_ready, then read the x/y counters, hit vector and fault logic.

## Vivado on Windows for the original core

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
