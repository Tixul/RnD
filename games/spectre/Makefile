NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/prio.rel $(OBJ_DIR)/src/dac1.rel $(OBJ_DIR)/src/gfx.rel
.PHONY: all
all: bin/spectre.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/assets.h src/son.h src/son.inc src/pcm.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/spectre.ngc: $(OBJS) ngpc.lcf Makefile
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/spectre.ngc
	$(PYTHON) tools/mkheader.py bin/spectre.ngc 0x200040 SPECTRE
	$(PYTHON) tools/pad.py bin/spectre.ngc 4 bin/spectre.ngc
