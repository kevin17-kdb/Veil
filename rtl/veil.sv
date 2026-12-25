// RGB888 raster order. All ports synchronous to clk.
// Each 48-bit region from MSB to LSB: y_end, x_end, y_start, x_start.
module veil #(
    parameter integer WIDTH=1920, HEIGHT=1080, REGIONS=4
)(
    input wire clk, rst,
    input wire s_valid, output wire s_ready,
    input wire [23:0] s_rgb, input wire s_sof, s_eol,
    input wire cfg_valid,
    input wire [REGIONS-1:0] cfg_enable,
    input wire [48*REGIONS-1:0] cfg_rect,
    output reg m_valid, input wire m_ready,
    output reg [23:0] m_rgb, output reg m_sof, m_eol,
    output reg m_hidden, m_fault
);
    localparam [11:0] LAST_X=12'(WIDTH-1), LAST_Y=12'(HEIGHT-1);
    reg [11:0] next_x, next_y;
    reg locked;
    reg [REGIONS-1:0] enabled;
    reg [REGIONS*48-1:0] rect;

    // Bypass saved policy for the first pixel, including (0,0).
    wire [11:0] x = s_sof ? 0 : next_x;
    wire [11:0] y = s_sof ? 0 : next_y;
    wire [REGIONS-1:0] use_en = s_sof ? cfg_enable : enabled;
    wire [REGIONS*48-1:0] use_rect = s_sof ? cfg_rect : rect;
    wire [REGIONS-1:0] hit, bad;
    genvar i;
    generate for(i=0;i<REGIONS;i=i+1) begin: zone
        wire [11:0] x0,y0,x1,y1;
        assign {y1,x1,y0,x0}=use_rect[i*48+:48];
        assign bad[i]=use_en[i] && (x0>=x1 || y0>=y1 ||
                                    x1>12'(WIDTH) || y1>12'(HEIGHT));
        assign hit[i]=use_en[i] && x>=x0 && x<x1 && y>=y0 && y<y1;
    end endgenerate
    wire policy_ok=cfg_valid && (|cfg_enable) && !(|bad);
    wire fault=(s_sof ? !policy_ok : !locked) || (s_eol != (x==LAST_X));
    wire hide=fault || (|hit);
    assign s_ready=!rst && (!m_valid || m_ready);

    always @(posedge clk) begin
        if (rst) begin
            m_valid<=0; m_rgb<=0; m_sof<=0; m_eol<=0;
            m_hidden<=1; m_fault<=1; locked<=0;
            next_x<=0; next_y<=0; enabled<=0; rect<=0;
        end else if (s_ready) begin
            m_valid<=s_valid;
            if (s_valid) begin
                m_rgb<=hide ? 24'h000000 : s_rgb;
                m_hidden<=hide; m_fault<=fault;
                m_sof<=s_sof; m_eol<=s_eol;
                if (s_sof) begin
                    enabled<=cfg_enable;
                    rect<=cfg_rect;
                end
                // After the last pixel another SOF is mandatory.
                locked<=!fault && !(x==LAST_X && y==LAST_Y);
                next_x<=x==LAST_X ? 12'd0 : x+12'd1;
                next_y<=x==LAST_X ? (y==LAST_Y ? 12'd0 : y+12'd1) : y;
            end
        end
    end
endmodule
