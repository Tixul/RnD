OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/upload.rel
.PHONY: all
all: bin/braise-sous-zero.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/data.h src/font.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/braise-sous-zero.ngc: $(OBJS) ngpc.lcf Makefile
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/braise-sous-zero.ngc
	$(PYTHON) tools/mkheader.py bin/braise-sous-zero.ngc 0x200040 BRAISE_ZERO
	$(PYTHON) tools/pad.py bin/braise-sous-zero.ngc 4 bin/braise-sous-zero.ngc
