NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/decode.rel
.PHONY: all
all: bin/tile-video.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/assets.h src/font.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/tile-video.ngc: $(OBJS) ngpc.lcf Makefile build/stream.bin
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/main.ngc
	$(PYTHON) tools/mkheader.py bin/main.ngc 0x200040 VIDEOTUILE
	$(PYTHON) tools/pad.py bin/main.ngc 16 bin/tile-video.ngc
	$(PYTHON) tools/insert_blob.py bin/tile-video.ngc build/stream.bin 0x20000
