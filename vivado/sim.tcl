set root [file normalize [file join [file dirname [info script]] ..]]
cd $root
create_project -force veil_sim build/veil_sim -part xc7a35tcpg236-1
add_files rtl/veil.sv
add_files -fileset sim_1 tests/tb.sv
set_property top veil [get_filesets sources_1]
set_property top tb [get_filesets sim_1]
set_property xsim.simulate.runtime 0ns [get_filesets sim_1]
launch_simulation
log_wave -r /tb/*
run all
