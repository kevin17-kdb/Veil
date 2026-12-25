cd [file normalize [file join [file dirname [info script]] ..]]
file mkdir build
read_verilog -sv rtl/veil.sv
synth_design -top veil -mode out_of_context -part xc7a35tcpg236-1
create_clock -period 10.000 [get_ports clk]
set_input_delay 1 -clock clk [all_inputs -no_clocks]
set_output_delay 1 -clock clk [all_outputs]
report_utilization -file build/area.rpt
report_timing_summary -file build/pre_route.rpt
write_checkpoint -force build/veil.dcp
