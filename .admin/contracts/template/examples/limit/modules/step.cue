@experiment(functions)

package modules

import "list"

#Level: int & >=0 & <=100

#StepFn: func(level: #Level, correction: int) -> #Level

_step: func(level: #Level, correction: int) -> #Level: list.Max([0, list.Min([100, level + correction])])

#Step: #StepFn & _step
