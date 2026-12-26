"""Slots of the stock widgets the planning page is made of, and the mouse button it reads.

C34 put a button beside the road list. Since C45 planning has a tab of its own, see map_panel_c42.
"""
MOUSE=0                         # manager field, counted from the first one
VIEW=10                         # UiScreenController.view
PARENT,VISIBLE,PLACE,HOVER,LABEL,HINT=123,203,208,262,325,327   # SetParent, SetVisible, SetPos, IsMouseOver, SetLabel, SetSwitcherKey

def manager_fields(first,hold):return [(first+MOUSE,b'autoPanelMouse',hold)]
