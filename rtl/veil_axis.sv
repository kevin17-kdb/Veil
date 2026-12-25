// One DMA packet = 7 configuration words + W*H pixels. Little-endian words.
// Output is W*H words. The final byte carries hidden (bit 24) and fault (25).
module veil_axis #(
    parameter integer WIDTH=1280, HEIGHT=720
)(
    input wire aclk, aresetn,
    input wire [31:0] s_axis_tdata,
    input wire [3:0] s_axis_tkeep,
    input wire s_axis_tvalid, s_axis_tlast,
    output wire s_axis_tready,
    output wire [31:0] m_axis_tdata,
    output wire [3:0] m_axis_tkeep,
    output wire m_axis_tvalid, m_axis_tlast,
    input wire m_axis_tready
);
    reg [2:0] index_q;
    reg [191:0] rect;
    reg [3:0] en;
    reg valid_header, poison, last_q;
    reg [11:0] x,y;
    wire payload = index_q == 7;
    wire sof = (x==0 && y==0);
    wire eol = x==12'(WIDTH-1);
    wire final_pixel = eol && (y==12'(HEIGHT-1));
    wire partial_word = s_axis_tkeep != 4'hf;
    wire broken = poison || partial_word || (s_axis_tlast != final_pixel);
    wire ready, hidden, fault, out_sof, out_eol;
    wire [23:0] rgb;
    reg bad_q;
    assign s_axis_tready = aresetn && (!payload || ready);
    wire take = s_axis_tready && s_axis_tvalid;
    veil #(.WIDTH(WIDTH),.HEIGHT(HEIGHT)) core (
        .clk(aclk),.rst(!aresetn),.cfg_valid(valid_header),
        .cfg_enable(en),.cfg_rect(rect),
        .s_valid(payload && s_axis_tvalid),.s_ready(ready),
        .s_sof(sof),.s_eol(eol),.s_rgb(s_axis_tdata[23:0]),
        .m_ready(m_axis_tready),.m_valid(m_axis_tvalid),
        .m_rgb(rgb),.m_hidden(hidden),.m_fault(fault),
        .m_sof(out_sof),.m_eol(out_eol)
    );
    assign m_axis_tdata = {4'b0,out_sof,out_eol,fault|bad_q,hidden|bad_q,
                           bad_q ? 24'b0 : rgb};
    assign m_axis_tkeep = 4'hf;
    assign m_axis_tlast = last_q;
    always @(posedge aclk) begin
        if(!aresetn) begin
            index_q<=0; rect<=0; en<=0; x<=0; y<=0;
            valid_header<=0; poison<=0; last_q<=0; bad_q<=0;
        end else if(take) begin
            if(!payload) begin
                if(index_q==0) begin
                    valid_header<=s_axis_tdata[31:4]==28'h5645490;
                    en<=s_axis_tdata[3:0];
                end else rect<={s_axis_tdata,rect[191:32]};
                index_q<=index_q+1'b1;
                poison<=poison || partial_word || s_axis_tlast;
            end else begin
                last_q<=final_pixel;
                bad_q<=broken;
                poison<=broken;
                x<=eol ? 0 : x+1'b1;
                if(eol) y<=y+1'b1;
                if(final_pixel) begin
                    index_q<=0; poison<=0; y<=0;
                end
            end
        end
    end
endmodule
