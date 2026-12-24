NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
ROM = bin/cloud-shadows.ngc
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/blit.rel $(OBJ_DIR)/src/masque.rel $(OBJ_DIR)/src/ombres.rel
.PHONY: all
all: $(ROM)
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/monde.h src/perso.h src/son.h src/son.inc src/font.h src/nuages.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
$(ROM): $(OBJS) ngpc.lcf Makefile build/perso.bin build/rom_plan.txt
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/main.ngc
	$(PYTHON) tools/mkheader.py bin/main.ngc 0x200040 OMBRES_NUAGE
	$(PYTHON) tools/pad.py bin/main.ngc 32 $(ROM)
	$(PYTHON) tools/place.py build/rom_plan.txt $(ROM)
