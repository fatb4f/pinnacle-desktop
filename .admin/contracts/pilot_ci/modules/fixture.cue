package modules

// Public immutable identities reviewed from schema e40ae153. This is policy
// data for a read-only inventory; no fixture mutation is permitted here.
fixture: {
	"issues": [
		{
			"number":      10
			"id":          7066133771
			"node_id":     "I_kwDOWWHq_c8AAAABpSylCw"
			"title":       "Pilot:Umbrella"
			"body_sha256": "e3a31905209e9b06a4d860ddab8b2d4d2f1b8ba934c91cb0f227dc4763446b61"
			"labels": [
				13509180042,
				13509180104,
				13509180275,
				13509180355,
			]
			"milestone": 0
			"state":     "open"
			"pr":        false
		},
		{
			"number":      11
			"id":          7066133976
			"node_id":     "I_kwDOWWHq_c8AAAABpSyl2A"
			"title":       "Pilot:Implementation"
			"body_sha256": "f4c2d9ba6e359875450e24c196fcfe9b5f17ec5cc72f6696050bd7ebbbf95097"
			"labels": [
				13509180042,
				13509180176,
				13509180275,
				13509180355,
			]
			"milestone": 20636067
			"state":     "open"
			"pr":        false
		},
		{
			"number":      12
			"id":          7066134224
			"node_id":     "I_kwDOWWHq_c8AAAABpSym0A"
			"title":       "Pilot:Schema"
			"body_sha256": "fadb1279e9138653001ec7262169d977875b109235af39ddc8539594c61770fa"
			"labels": [
				13509180042,
				13509180219,
				13509180275,
				13509180355,
			]
			"milestone": 20636067
			"state":     "open"
			"pr":        false
		},
		{
			"number":      13
			"id":          7066134477
			"node_id":     "I_kwDOWWHq_c8AAAABpSynzQ"
			"title":       "Pilot:Adapter"
			"body_sha256": "a8ffc7a3adc40f5b45ff43cfe0a08fad9a76eb7bf5a54aa87d3d098f01fa0007"
			"labels": [
				13509180042,
				13509180219,
				13509180275,
				13509180355,
			]
			"milestone": 20636067
			"state":     "open"
			"pr":        false
		},
		{
			"number":      14
			"id":          7066134745
			"node_id":     "I_kwDOWWHq_c8AAAABpSyo2Q"
			"title":       "Pilot:Verification"
			"body_sha256": "a76a8119f078890c02c572346b8351e903bcdcb4e5bf01685e8a5493d4e68a79"
			"labels": [
				13509180042,
				13509180219,
				13509180275,
				13509180355,
			]
			"milestone": 20636067
			"state":     "open"
			"pr":        false
		},
	]
	"labels": [
		{
			"id":      13509180042
			"node_id": "LA_kwDOWWHq_c8AAAADJTW6ig"
			"name":    "pilot:governance"
		},
		{
			"id":      13509180104
			"node_id": "LA_kwDOWWHq_c8AAAADJTW6yA"
			"name":    "kind:umbrella"
		},
		{
			"id":      13509180176
			"node_id": "LA_kwDOWWHq_c8AAAADJTW7EA"
			"name":    "kind:proposal"
		},
		{
			"id":      13509180219
			"node_id": "LA_kwDOWWHq_c8AAAADJTW7Ow"
			"name":    "kind:fragment"
		},
		{
			"id":      13509180275
			"node_id": "LA_kwDOWWHq_c8AAAADJTW7cw"
			"name":    "origin:conversation"
		},
		{
			"id":      13509180355
			"node_id": "LA_kwDOWWHq_c8AAAADJTW7ww"
			"name":    "profile:offline"
		},
	]
	"milestone": {
		"id":     20636067
		"number": 1
		"title":  "Pilot:Governance"
		"state":  "open"
		"members": [
			11,
			12,
			13,
			14,
		]
		"node_id": "MI_kwDOWWHq_c4BOuGj"
	}
	"relations": [
		{
			"kind":   "parent"
			"source": 10
			"target": 11
		},
		{
			"kind":   "parent"
			"source": 11
			"target": 12
		},
		{
			"kind":   "parent"
			"source": 11
			"target": 13
		},
		{
			"kind":   "parent"
			"source": 11
			"target": 14
		},
		{
			"kind":   "blocks"
			"source": 12
			"target": 13
		},
		{
			"kind":   "blocks"
			"source": 12
			"target": 14
		},
		{
			"kind":   "blocks"
			"source": 13
			"target": 14
		},
	]
}
