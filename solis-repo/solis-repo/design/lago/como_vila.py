"""Roda um script da vila com o lago no lugar dela: python como_vila.py materiais | placas 8 | empacota ceus lut malha plantas sondas
Os scripts de ../cidade não têm nada da vila por dentro; o que é de cada lugar está no leva.py e no quadro.py dele."""
import sys,os; A_=os.path.dirname(os.path.abspath(__file__)); N_=sys.argv[1]; sys.argv=sys.argv[1:]; sys.path[:0]=[A_,A_+'/../cidade',A_+'/../casa',A_+'/../galpao']; import leva
__file__=f'{A_}/{N_}.py'; exec(compile(open(f'{A_}/../cidade/{N_}.py').read(),f'cidade/{N_}.py','exec'),globals())
