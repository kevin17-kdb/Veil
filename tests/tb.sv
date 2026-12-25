`timescale 1ns/1ps
module tb;
`ifdef TRACE_DEMO
    initial begin $dumpfile("reports/demo.vcd"); $dumpvars(0,tb); end
`endif
    reg clk=0,rst=1,s_valid=0,m_ready=1,s_sof=0,s_eol=0,cfg_valid=1;
    reg [23:0] s_rgb=24'h123456;
    reg [3:0] cfg_enable=1;
    reg [191:0] cfg_rect={144'b0,12'd2,12'd3,12'd0,12'd1};
    wire s_ready,m_valid,m_sof,m_eol,m_hidden,m_fault;
    wire [23:0] m_rgb;
    veil #(.WIDTH(4),.HEIGHT(2)) dut(.*);
    always #5 clk=~clk;
    integer n;
    initial begin
        repeat(2) @(negedge clk);
        rst=0; s_valid=1;
        for(n=0;n<16;n=n+1) begin
            s_sof=(n%8==0); s_eol=(n%4==3);
            cfg_valid=(n<8);
            s_rgb=24'h112200+n[23:0];
            @(negedge clk);
            if(m_valid!==1 || m_fault!==(n>=8) ||
               m_rgb!==((n>=8 || n%4==1 || n%4==2) ? 24'd0 : s_rgb))
                $fatal(1,"Bad pixel %d",n);
            if(n==2) begin
                m_ready=0; s_valid=0;
                repeat(3) begin
                    @(negedge clk);
                    if(s_ready!==0 || m_valid!==1 || m_rgb!==0) $fatal(1,"Stall");
                end
                m_ready=1; s_valid=1;
            end
        end
        s_valid=0;
        $display("PASS: mask, stall and missing policy");
        $finish;
    end
endmodule
