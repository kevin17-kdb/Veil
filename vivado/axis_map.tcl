cd [file normalize [file join [file dirname [info script]] ..]]
file mkdir build
read_verilog -sv {rtl/veil.sv rtl/veil_axis.sv}
synth_design -top veil_axis -mode out_of_context -part xc7z020clg400-1
create_clock -period 10.000 [get_ports aclk]
set_input_delay 1 -clock aclk [all_inputs -no_clocks]
set_output_delay 1 -clock aclk [all_outputs]
report_utilization -file build/axis_area.rpt
report_timing_summary -file build/axis_pre_route.rpt
write_checkpoint -force build/veil_axis.dcp
